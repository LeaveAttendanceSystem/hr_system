from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import Employee

@receiver(post_save, sender=User)
def create_employee_profile(sender, instance, created, **kwargs):
    if created and not instance.is_superuser:
        Employee.objects.get_or_create(
            user=instance,
            defaults={
                'name': instance.get_full_name() or instance.username,
                'email': instance.email if instance.email else f"{instance.username}@example.com",
                'department': 'Not Assigned',
                'position': 'Employee',
            }
        )