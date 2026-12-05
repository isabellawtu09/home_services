from .models import User


def current_user(request):
    """Make the logged-in user available to every template as `current_user`."""
    user_id = request.session.get('user_id')
    if not user_id:
        return {'current_user': None}
    return {'current_user': User.objects.filter(user_id=user_id).first()}
