from django.conf import settings
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny
from rest_framework.routers import DefaultRouter
from apps.expenses.views import ExpenseViewSet
from apps.accounts import views as auth_views
from apps.accounts.views import AdminViewSet
from apps.audit.views import AuditLogViewSet
from apps.backups.views import BackupStatusView
from apps.core.views import ContactView, HealthView
from apps.donations.views import DonationViewSet, DonorViewSet
from apps.members.views import MemberViewSet
from apps.notifications.views import NotificationViewSet
from apps.payments.views import PaymentViewSet
from apps.reports import views as report_views

router = DefaultRouter()
router.register('members', MemberViewSet, basename='member')
router.register('payments', PaymentViewSet, basename='payment')
router.register('donors', DonorViewSet, basename='donor')
router.register('donations', DonationViewSet, basename='donation')
router.register('admins', AdminViewSet, basename='admin')
router.register('audit-logs', AuditLogViewSet, basename='auditlog')
router.register('notifications', NotificationViewSet, basename='notification')
router.register('expenses', ExpenseViewSet, basename='expense')
auth_patterns = [
    path('token/', auth_views.LoginView.as_view()),  # path used by the React app
    path('login/', auth_views.LoginView.as_view()),  # spec alias
    path('token/refresh/', auth_views.RefreshView.as_view()),
    path('refresh/', auth_views.RefreshView.as_view()),
    path('logout/', auth_views.LogoutView.as_view()),
    path('mfa/verify/', auth_views.MFAVerifyView.as_view()),
    path('mfa/setup/', auth_views.MFASetupView.as_view()),
    path('mfa/enable/', auth_views.MFAEnableView.as_view()),
    path('mfa/disable/', auth_views.MFADisableView.as_view()),
    path('me/', auth_views.MeView.as_view()),
    path('change-password/', auth_views.ChangePasswordView.as_view()),
    path('password-reset/', auth_views.PasswordResetRequestView.as_view()),
    path('password-reset/confirm/', auth_views.PasswordResetConfirmView.as_view()),
]

report_patterns = [
    path('summary/', report_views.SummaryView.as_view()),
    path('member-wise/', report_views.MemberWiseView.as_view()),
    path('export/<str:kind>/', report_views.ExportView.as_view()),
    path('<str:period>/', report_views.PeriodReportView.as_view()),  # daily|weekly|monthly|yearly
]

api = [
    path('health/', HealthView.as_view()),
    path('contact/', ContactView.as_view()),
    path('auth/', include(auth_patterns)),
    path('reports/', include(report_patterns)),
    path('backups/status/', BackupStatusView.as_view()),
    path('', include(router.urls)),
]
if settings.ENABLE_API_DOCS:
    api += [
        path('schema/', SpectacularAPIView.as_view(permission_classes=[AllowAny]), name='schema'),
        path('docs/', SpectacularSwaggerView.as_view(url_name='schema', permission_classes=[AllowAny])),
    ]

urlpatterns = [path('api/', include(api))]
