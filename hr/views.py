from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.db.models.functions import ExtractMonth
import json
from .models import LeaveRequest, Employee, Attendance, Notification
from .forms import LeaveRequestForm, ManagerCommentForm
from datetime import date
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from django.http import JsonResponse


def is_manager_or_admin(user):
    return user.is_superuser


def user_login(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('home')
    else:
        form = AuthenticationForm()

    return render(request, 'hr/login.html', {
        'form': form,
        'hide_layout': True
    })


def user_logout(request):
    logout(request)
    return redirect('login')


@login_required
def home(request):
    can_manage = is_manager_or_admin(request.user)

    total_leaves = 0
    approved_leaves = 0
    rejected_leaves = 0
    pending_leaves = 0
    leave_balance = 30
    used_days = 0
    recent_requests = LeaveRequest.objects.none()
    today_attendance = None
    today_status = 'Absent'

    if can_manage:
        requests_set = LeaveRequest.objects.all().order_by('-id')
        recent_requests = requests_set[:3]
    else:
        try:
            employee = Employee.objects.get(user=request.user)

            requests_set = LeaveRequest.objects.filter(employee=employee).order_by('-id')
            used_days = requests_set.filter(status='Approved').count()
            leave_balance = 30 - used_days
            recent_requests = requests_set[:2]

            today_attendance = Attendance.objects.filter(
                employee=employee,
                date=date.today()
            ).first()

            approved_leave_today = LeaveRequest.objects.filter(
                employee=employee,
                status='Approved',
                start_date__lte=date.today(),
                end_date__gte=date.today()
            ).exists()

            if today_attendance:
                today_status = today_attendance.status
            elif approved_leave_today:
                today_status = 'On Leave'
            else:
                today_status = 'Absent'

        except Employee.DoesNotExist:
            requests_set = LeaveRequest.objects.none()
            recent_requests = LeaveRequest.objects.none()

    total_leaves = requests_set.count()
    approved_leaves = requests_set.filter(status='Approved').count()
    rejected_leaves = requests_set.filter(status='Rejected').count()
    pending_leaves = requests_set.filter(status='Pending').count()

    monthly_data = (
        requests_set
        .annotate(month=ExtractMonth('start_date'))
        .values('month')
        .annotate(count=Count('id'))
        .order_by('month')
    )

    chart_months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    chart_values = [0] * 12

    for item in monthly_data:
        if item['month']:
            chart_values[item['month'] - 1] = item['count']

    dept_labels = []
    dept_counts = []

    if can_manage:
        dept_data = LeaveRequest.objects.values('employee__department').annotate(count=Count('id'))
        for item in dept_data:
            dept_labels.append(item['employee__department'] if item['employee__department'] else "General")
            dept_counts.append(item['count'])

    context = {
        'total_leaves': total_leaves,
        'approved_leaves': approved_leaves,
        'rejected_leaves': rejected_leaves,
        'pending_leaves': pending_leaves,
        'leave_balance': leave_balance,
        'used_days': used_days,
        'chart_months': json.dumps(chart_months),
        'chart_values': json.dumps(chart_values),
        'dept_labels': json.dumps(dept_labels),
        'dept_counts': json.dumps(dept_counts),
        'recent_requests': recent_requests,
        'can_manage': can_manage,
        'today_attendance': today_attendance,
        'today_status': today_status,
    }

    return render(request, 'hr/home.html', context)


@login_required
def leave_list(request):
    status_filter = request.GET.get('status')
    type_filter = request.GET.get('leave_type')

    can_manage = is_manager_or_admin(request.user)

    if can_manage:
        leaves = LeaveRequest.objects.all().order_by('-id')
    else:
        try:
            employee = Employee.objects.get(user=request.user)
            leaves = LeaveRequest.objects.filter(employee=employee).order_by('-id')
        except Employee.DoesNotExist:
            leaves = LeaveRequest.objects.none()

    if status_filter:
        leaves = leaves.filter(status=status_filter)

    if type_filter:
        leaves = leaves.filter(leave_type=type_filter)

    context = {
        'leaves': leaves,
        'status_filter': status_filter,
        'type_filter': type_filter,
        'pending_leaves': leaves.filter(status='Pending').count(),
        'can_manage': can_manage,
    }

    return render(request, 'hr/leave_list.html', context)


@login_required
def create_leave(request):
    try:
        employee = Employee.objects.get(user=request.user)
    except Employee.DoesNotExist:
        return render(request, 'hr/create_leave.html', {
            'form': None,
            'error': 'No employee profile is linked to this user.'
        })

    if request.method == 'POST':
        form = LeaveRequestForm(request.POST, request.FILES)
        if form.is_valid():
            leave = form.save(commit=False)

            
            if leave.leave_type == "Other":
                leave.reason = leave.other_reason
            else:
                leave.other_reason = None

            leave.employee = employee
            leave.save()

            messages.success(request, 'Your leave request has been submitted successfully.')
            return redirect('leave_list')
    else:
        form = LeaveRequestForm()

    return render(request, 'hr/create_leave.html', {'form': form})


@login_required
def approve_leave(request, leave_id):
    if not is_manager_or_admin(request.user):
        return redirect('leave_list')

    leave = get_object_or_404(LeaveRequest, id=leave_id)

    if leave.status != 'Pending':
        return redirect('leave_list')

    if request.method == 'POST':
        form = ManagerCommentForm(request.POST, instance=leave)
        if form.is_valid():
            leave = form.save(commit=False)
            leave.status = 'Approved'
            leave.save()
            Notification.objects.create(
    employee=leave.employee,
    message='Your leave request has been approved.'
)

            send_mail(
                'Leave Request Approved',
                'Your leave request has been approved.',
                settings.DEFAULT_FROM_EMAIL,
                ['mytestingemail75@gmail.com'],
                fail_silently=False,
            )

            messages.success(request, 'Leave request approved successfully.')
            return redirect('leave_list')
    else:
        form = ManagerCommentForm(instance=leave)

    return render(request, 'hr/approve_leave.html', {'form': form, 'leave': leave})


@login_required
def reject_leave(request, leave_id):
    if not is_manager_or_admin(request.user):
        return redirect('leave_list')

    leave = get_object_or_404(LeaveRequest, id=leave_id)

    if leave.status != 'Pending':
        return redirect('leave_list')

    if request.method == 'POST':
        form = ManagerCommentForm(request.POST, instance=leave)
        if form.is_valid():
            leave = form.save(commit=False)
            leave.status = 'Rejected'
            leave.save()
            Notification.objects.create(
    employee=leave.employee,
    message='Your leave request has been rejected.'
)

            send_mail(
                'Leave Request Rejected',
                'Your leave request has been rejected.',
                settings.DEFAULT_FROM_EMAIL,
                ['mytestingemail75@gmail.com'],
                fail_silently=False,
            )

            messages.success(request, 'Leave request rejected successfully.')
            return redirect('leave_list')
    else:
        form = ManagerCommentForm(instance=leave)

    return render(request, 'hr/reject_leave.html', {'form': form, 'leave': leave})


@login_required
def mark_attendance(request):
    try:
        employee = Employee.objects.get(user=request.user)
    except Employee.DoesNotExist:
        return redirect('home')

    today = date.today()

    existing_attendance = Attendance.objects.filter(employee=employee, date=today).first()
    if existing_attendance:
        return redirect('home')

    if request.method == 'POST':
        status = request.POST.get('status')

        if status in ['Present', 'Late']:
            Attendance.objects.create(
                employee=employee,
                date=today,
                status=status
            )

            Notification.objects.create(
                employee=employee,
                message=f'Attendance marked successfully as {status}.'
            )

            messages.success(request, f'Attendance marked successfully as {status}.')

        return redirect('home')

    return render(request, 'hr/mark_attendance.html', {'today': today})

@login_required
def mark_notifications_read(request):
    try:
        employee = Employee.objects.get(user=request.user)
        Notification.objects.filter(employee=employee, is_read=False).update(is_read=True)
    except Employee.DoesNotExist:
        pass

    return JsonResponse({'status': 'success'})