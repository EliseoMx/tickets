import re
import shutil
import tempfile
from io import BytesIO

from axes.models import AccessAttempt
from django.conf import settings
from django.core import mail
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image
from pypdf import PdfReader

from .models import Empresa, Ticket, TicketImagen, Usuario
from .services import cerrar_ticket_definitivo


def png():
    archivo = BytesIO()
    Image.new('RGB', (20, 20), 'red').save(archivo, 'PNG')
    return archivo.getvalue()


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    SITE_URL='https://soporte.example.com', DEFAULT_FROM_EMAIL='soporte@example.com',
    SECURE_PROXY_SSL_HEADER=None, SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False,
    ALLOWED_HOSTS=['testserver'],
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],  # solo para que corran rápido
)
class Base(TestCase):
    def setUp(self):
        carpeta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, carpeta, ignore_errors=True)
        ajustes = override_settings(MEDIA_ROOT=carpeta)
        ajustes.enable()
        self.addCleanup(ajustes.disable)

        self.empresa = Empresa.objects.create(nombre='Uno')
        self.otra = Empresa.objects.create(nombre='Dos')
        self.ana = self.crear('ana', self.empresa)
        self.beto = self.crear('beto', self.empresa)

    def crear(self, nombre, *empresas, **extra):
        usuario = Usuario.objects.create_user(
            username=nombre, email=f'{nombre}@example.com', password='1234', telefono='1', **extra)
        usuario.empresas.set(empresas)
        return usuario

    def login(self, usuario, password, ip='203.0.113.1', ruta='/login/', agente='x'):
        self.client.logout()
        return self.client.post(
            ruta, {'username': usuario, 'password': password}, REMOTE_ADDR=ip, HTTP_USER_AGENT=agente).status_code


class BloqueoTests(Base):
    def test_cambiar_de_ip_no_da_mas_intentos(self):
        codigos = [self.login('ana', '0000', ip=f'203.0.113.{n}', agente=f'nav{n}') for n in range(1, 7)]
        self.assertEqual(codigos, [200, 200, 200, 200, 429, 429])
        self.assertEqual(self.login('ana', '1234', ip='198.51.100.9'), 429)

    def test_usuario_correo_y_mayusculas_cuentan_juntos(self):
        nombres = ['ana', 'ANA', 'ana@example.com', 'Ana@Example.com', ' ana ']
        self.assertEqual([self.login(n, '0000') for n in nombres][-1], 429)
        self.assertEqual(self.login('ana', '1234'), 429)

    def test_admin_comparte_el_bloqueo(self):
        for n in range(5):
            self.login('ana', '0000', ip=f'203.0.113.{n}', ruta='/admin/login/')
        self.assertEqual(self.login('ana', '1234'), 429)

    def test_no_afecta_a_otros_usuarios(self):
        for _ in range(6):
            self.login('ana', '0000')
        self.assertEqual(self.login('beto', '1234'), 302)

    def test_entrar_bien_reinicia_la_cuenta(self):
        for _ in range(4):
            self.login('ana', '0000')
        self.assertEqual(self.login('ana@example.com', '1234'), 302)
        self.assertEqual([self.login('ana', '0000') for _ in range(4)], [200] * 4)

    def test_insistir_no_alarga_el_bloqueo(self):
        for _ in range(5):
            self.login('ana', '0000')
        antes = AccessAttempt.objects.latest('attempt_time').attempt_time
        self.login('ana', '0000')
        self.assertEqual(AccessAttempt.objects.latest('attempt_time').attempt_time, antes)


class ArchivosTests(Base):
    def setUp(self):
        super().setUp()
        self.ticket = Ticket.objects.create(
            empresa=self.empresa, cliente=self.ana, tipo='incidente', titulo='t', descripcion='d',
            medio_contacto='correo', dato_contacto='a')
        adjunto = TicketImagen.objects.create(ticket=self.ticket, imagen=ContentFile(png(), 'a.png'))
        cerrar_ticket_definitivo(self.ticket, motivo=Ticket.MotivoCierre.CLIENTE, cerrado_por=self.ana)
        self.empresa.logo.save('logo.png', ContentFile(png()))
        self.adjunto, self.pdf, self.logo = adjunto.imagen.url, self.ticket.pdf_cierre.url, self.empresa.logo.url

    def codigos(self, usuario=None):
        self.client.logout()
        if usuario:
            self.client.force_login(usuario, backend='django.contrib.auth.backends.ModelBackend')
        return [self.client.get('/' + u.lstrip('/')).status_code for u in (self.adjunto, self.pdf, self.logo)]

    def test_sin_sesion_manda_al_login(self):
        self.assertEqual(self.codigos(), [302, 302, 302])
        self.assertIn('/login/', self.client.get(self.pdf).url)

    def test_permisos_por_rol(self):
        self.assertEqual(self.codigos(self.ana), [200, 200, 200])
        self.assertEqual(self.codigos(self.beto), [404, 404, 200])  # misma empresa, ticket ajeno
        self.assertEqual(self.codigos(self.crear('soporte', self.empresa, rol='soporte')), [200, 200, 200])
        self.assertEqual(self.codigos(self.crear('agente', self.empresa, rol='agente')), [200, 200, 200])
        self.assertEqual(self.codigos(self.crear('ajeno', self.otra, rol='soporte')), [404, 404, 404])
        self.assertEqual(self.codigos(self.crear('jefe', is_superuser=True)), [200, 200, 200])

    def test_no_se_guarda_en_cache_ni_sale_de_la_carpeta(self):
        self.client.force_login(self.crear('jefe', is_superuser=True), backend='django.contrib.auth.backends.ModelBackend')
        self.assertIn('no-store', self.client.get(self.pdf)['Cache-Control'])
        for ruta in ('', '../manage.py', '..%2fmanage.py', 'no-existe.png'):
            self.assertIn(self.client.get('/media/' + ruta).status_code, (400, 404), ruta)

    def test_pdf_de_cierre_se_genera_y_se_envia(self):
        with self.ticket.pdf_cierre.open('rb') as archivo:
            lector = PdfReader(archivo)
            self.assertIn('ana', lector.pages[0].extract_text())
            self.assertTrue(any(len(p.images) for p in lector.pages))
        self.assertEqual(mail.outbox[0].attachments[0][2], 'application/pdf')

    def test_subir_adjunto(self):
        self.client.force_login(self.ana, backend='django.contrib.auth.backends.ModelBackend')
        datos = {'titulo': 'x', 'descripcion': 'y', 'medio_contacto': 'correo', 'dato_contacto': 'ana@example.com'}
        ruta = reverse('crear_ticket', args=[self.empresa.id, 'incidente'])
        for contenido, creados in ((b'<script>', 0), (png(), 1)):
            antes = TicketImagen.objects.count()
            self.client.post(ruta, {**datos, 'imagenes': SimpleUploadedFile('a.png', contenido, 'image/png')})
            self.assertEqual(TicketImagen.objects.count() - antes, creados)


class OlvidePasswordTests(Base):
    def pedir(self, identificador='ana', **extra):
        respuesta = self.client.post(reverse('olvide_password'), {'identificador': identificador}, follow=True, **extra)
        return [str(m) for m in respuesta.context['messages']]

    def liga(self):
        return re.search(r'https://soporte\.example\.com(/\S+)', mail.outbox[-1].body)[1]

    def usar(self, liga, pin='5678', confirmar=None):
        pagina = self.client.get(liga, follow=True)
        if not pagina.context['validlink']:
            return None
        return self.client.post(
            pagina.request['PATH_INFO'], {'nueva_password': pin, 'confirmar_password': confirmar or pin})

    def test_pedirla_no_cambia_el_pin(self):
        self.pedir()
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn('1234', mail.outbox[0].body)
        self.assertEqual(self.login('ana', '1234'), 302)

    def test_cambia_el_pin_una_sola_vez(self):
        self.pedir('ANA@example.com')
        liga = self.liga()
        self.assertRedirects(self.usar(liga), '/login/')
        self.assertIsNone(self.usar(liga, '9999'))
        self.assertEqual(self.login('ana', '1234'), 200)
        self.assertEqual(self.login('ana', '5678'), 302)

    def test_vence(self):
        self.pedir()
        with override_settings(PASSWORD_RESET_TIMEOUT=-1):
            self.assertIsNone(self.usar(self.liga()))

    def test_valida_el_pin(self):
        self.pedir()
        for pin, confirmar in (('12345', None), ('abcd', None), ('²²²²', None), ('5678', '5679')):
            self.assertEqual(self.usar(self.liga(), pin, confirmar).status_code, 200, pin)
        self.assertEqual(self.login('ana', '1234'), 302)

    def test_quita_el_bloqueo(self):
        for _ in range(5):
            self.login('ana', '0000')
        self.pedir()
        self.usar(self.liga())
        self.assertEqual(self.login('ana', '5678'), 302)

    def test_limite_diario_y_mismo_mensaje(self):
        mensajes = [self.pedir() for _ in range(5)] + [self.pedir('nadie')]
        self.assertEqual(len(mail.outbox), 3)
        self.assertTrue(all(m == mensajes[0] for m in mensajes))

    def test_cuentas_protegidas_e_inactivas_no_reciben_liga(self):
        self.crear('raiz', protegido=True, is_superuser=True)
        self.crear('baja', is_active=False)
        self.pedir('raiz')
        self.pedir('baja')
        self.assertEqual(mail.outbox, [])

    def test_liga_no_sirve_si_la_cuenta_se_desactiva(self):
        self.pedir()
        Usuario.objects.filter(pk=self.ana.pk).update(is_active=False)
        self.assertIsNone(self.usar(self.liga()))

    def test_la_liga_usa_site_url(self):
        with override_settings(ALLOWED_HOSTS=['*']):
            self.pedir(HTTP_HOST='malo.example.net')
        self.assertNotIn('malo', mail.outbox[0].body)
        self.assertIn(f'{settings.SITE_URL}/login/restablecer/', mail.outbox[0].body)
