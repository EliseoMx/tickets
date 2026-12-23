from django.db.models import Q
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model


def buscar_usuario(identificador):
    """Usuario cuyo username o correo coincide, sin importar mayúsculas/minúsculas, o None.
    Si hay varios con el mismo correo, regresa el más antiguo."""
    if not identificador:
        return None
    return get_user_model().objects.filter(
        Q(username__iexact=identificador) | Q(email__iexact=identificador)
    ).order_by('id').first()


def usuario_para_bloqueo(request, credentials=None):
    """Nombre con el que django-axes cuenta los intentos fallidos. Se puede entrar con usuario
    o con correo: ambos deben sumar al mismo contador."""
    if credentials:
        identificador = credentials.get('username')
    else:
        identificador = request.POST.get('username') if request else None
    identificador = (identificador or '').strip()
    usuario = buscar_usuario(identificador)
    return (usuario.username if usuario else identificador).lower()


class EmailOrUsernameBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        user = buscar_usuario(username)
        if user is None:
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
