from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    Client,
    DechargeVisa,
    Dossier,
    Echeance,
    Historique,
    ModelePiece,
    Paiement,
    Piece,
    RappelEnvoye,
    Reservation,
    Utilisateur,
)


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    list_display = ['username', 'nom', 'role', 'email', 'is_active']
    list_filter = ['role', 'is_active']
    fieldsets = UserAdmin.fieldsets + (('Agence', {'fields': ('nom', 'role')}),)
    add_fieldsets = UserAdmin.add_fieldsets + (('Agence', {'fields': ('nom', 'role', 'email')}),)


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ['nom', 'prenom', 'telephone', 'email', 'accepte_rappels']
    search_fields = ['nom', 'prenom', 'telephone']


@admin.register(Dossier)
class DossierAdmin(admin.ModelAdmin):
    list_display = ['numero', 'client', 'service', 'pays', 'ville', 'date_voyage', 'montant_total', 'agent', 'etape']
    list_filter = ['service', 'etape']
    search_fields = ['numero', 'client__nom', 'pays', 'ville']


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ['numero_recu', 'dossier', 'montant', 'date', 'moyen', 'type', 'utilisateur']
    list_filter = ['moyen', 'type']


admin.site.register(Reservation)
admin.site.register(DechargeVisa)
admin.site.register(ModelePiece)
admin.site.register(Piece)
admin.site.register(Echeance)
admin.site.register(Historique)
admin.site.register(RappelEnvoye)
