from django.contrib import admin
from django.urls import include, path
from drf_yasg import openapi
from drf_yasg.views import get_schema_view
from rest_framework import permissions

schema_view = get_schema_view(
    openapi.Info(
        title='API Adjoba Travel',
        default_version='v1',
        description="API de l'application de gestion d'Adjoba Travel : clients, dossiers, réservations, paiements, pièces, échéances, tableau de bord, statistiques et comptes.",
    ),
    public=True,
    permission_classes=[permissions.AllowAny],
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('agence.urls')),
    path('api/docs/', schema_view.with_ui('swagger', cache_timeout=0), name='docs-swagger'),
    path('api/redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='docs-redoc'),
    path('api/docs.json', schema_view.without_ui(cache_timeout=0), name='docs-json'),
]
