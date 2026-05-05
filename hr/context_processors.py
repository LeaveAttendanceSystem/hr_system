from .models import Employee, Notification

def notifications_context(request):
    notifications = []
    unread_notifications_count = 0

    if request.user.is_authenticated and not request.user.is_superuser:
        try:
            employee = Employee.objects.get(user=request.user)

            notifications = Notification.objects.filter(
                employee=employee
            ).order_by('-created_at')[:5]

            unread_notifications_count = Notification.objects.filter(
                employee=employee,
                is_read=False
            ).count()

        except Employee.DoesNotExist:
            pass

    return {
        'notifications': notifications,
        'unread_notifications_count': unread_notifications_count,
    }