from .models import UserFeedback

def feedback_notifications(request):
    if request.user.is_authenticated and request.user.is_staff:
        # केवल अनसुलझे (Pending) मैसेज की गिनती करें
        count = UserFeedback.objects.filter(is_resolved=False).count()
        return {'pending_count': count}
    return {'pending_count': 0}