from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

routeur = DefaultRouter()
routeur.register('utilisateurs', views.UtilisateurViewSet, basename='utilisateur')
routeur.register('clients', views.ClientViewSet, basename='client')
routeur.register('dossiers', views.DossierViewSet, basename='dossier')
routeur.register('reservations', views.ReservationViewSet, basename='reservation')
routeur.register('paiements', views.PaiementViewSet, basename='paiement')
routeur.register('modeles-pieces', views.ModelePieceViewSet, basename='modele-piece')
routeur.register('pieces', views.PieceViewSet, basename='piece')
routeur.register('echeances', views.EcheanceViewSet, basename='echeance')

urlpatterns = [
    path('auth/connexion/', views.ConnexionView.as_view(), name='connexion'),
    path('auth/rafraichir/', TokenRefreshView.as_view(), name='rafraichir'),
    path('auth/moi/', views.MoiView.as_view(), name='moi'),
    path('auth/mot-de-passe/', views.ChangerMotDePasseView.as_view(), name='mot-de-passe'),
    path('tableau-de-bord/', views.TableauDeBordView.as_view(), name='tableau-de-bord'),
    path('statistiques/', views.StatistiquesView.as_view(), name='statistiques'),
    path('', include(routeur.urls)),
]
