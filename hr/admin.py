from django.contrib import admin
from .models import Employee, LeaveRequest, Attendance

admin.site.register(Employee)
admin.site.register(LeaveRequest)
admin.site.register(Attendance)