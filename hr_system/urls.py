from django.contrib import admin
from django.urls import path
from hr import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('leaves/', views.leave_list, name='leave_list'),
    path('create/', views.create_leave, name='create_leave'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('approve/<int:leave_id>/', views.approve_leave, name='approve_leave'),
    path('reject/<int:leave_id>/', views.reject_leave, name='reject_leave'),
    path('attendance/mark/', views.mark_attendance, name='mark_attendance'),
    path('mark-attendance/', views.mark_attendance, name='mark_attendance'),
    path('notifications/read/', views.mark_notifications_read, name='mark_notifications_read'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)