from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (
    ETAPES,
    Client,
    DechargeVisa,
    Dossier,
    Echeance,
    Historique,
    ModelePiece,
    MoyenPaiement,
    Paiement,
    Piece,
    Reservation,
    Role,
    Service,
    StatutPiece,
    TypeEcheance,
    TypeVersement,
    Utilisateur,
)


def fcfa(montant):
    return f'{int(montant or 0):,}'.replace(',', ' ') + ' FCFA'


def date_fr(valeur):
    return valeur.strftime('%d/%m/%Y') if valeur else '—'


def nom_client(client):
    return f'{client.nom} {client.prenom}'.strip()


def tracer(dossier, utilisateur, action):
    return Historique.objects.create(dossier=dossier, utilisateur=utilisateur, action=action)


def prochain_numero_dossier():
    numeros = Dossier.objects.values_list('numero', flat=True)
    plus_grand = max((int(n) for n in numeros if n.isdigit()), default=0)
    return f'{plus_grand + 1:04d}'


def prochain_numero_recu():
    numeros = Paiement.objects.values_list('numero_recu', flat=True)
    plus_grand = max((int(n.replace('R-', '')) for n in numeros if n.replace('R-', '').isdigit()), default=0)
    return f'R-{plus_grand + 1:06d}'


def total_paye(dossier):
    return dossier.paiements.aggregate(total=Sum('montant'))['total'] or Decimal(0)


def reste_a_payer(dossier):
    return max(Decimal(0), dossier.montant_total - total_paye(dossier))


def trop_percu(dossier):
    return max(Decimal(0), total_paye(dossier) - dossier.montant_total)


def reste_client(client):
    return sum((reste_a_payer(d) for d in client.dossiers.all()), Decimal(0))


def reste_apres_paiement(paiement):
    deja = paiement.dossier.paiements.filter(date_heure_saisie__lte=paiement.date_heure_saisie).aggregate(total=Sum('montant'))['total'] or Decimal(0)
    return max(Decimal(0), paiement.dossier.montant_total - deja)


def modeles_pour(service, pays):
    exacts = ModelePiece.objects.filter(service=service, pays=pays)
    if exacts.exists():
        return exacts
    return ModelePiece.objects.filter(service=service, pays='*')


def responsable_paiements(dossier):
    comptable = Utilisateur.objects.filter(role=Role.COMPTABLE, is_active=True).order_by('id').first()
    if comptable:
        return comptable
    directrice = Utilisateur.objects.filter(role=Role.DIRECTRICE, is_active=True).order_by('id').first()
    return directrice or dossier.agent


@transaction.atomic
def creer_dossier(donnees, utilisateur):
    dossier = Dossier.objects.create(numero=prochain_numero_dossier(), etape=2, date_creation=timezone.localdate(), **donnees)
    for modele in modeles_pour(dossier.service, dossier.pays):
        Piece.objects.create(dossier=dossier, modele=modele)
    Echeance.objects.create(
        dossier=dossier,
        type=TypeEcheance.DEPART,
        date=dossier.date_voyage,
        action='Départ du client',
        responsable=dossier.agent,
    )
    Echeance.objects.create(
        dossier=dossier,
        type=TypeEcheance.LIMITE_PAIEMENT,
        date=dossier.date_voyage - timedelta(days=7),
        action='Solde à payer avant le départ',
        responsable=responsable_paiements(dossier),
    )
    if dossier.service == Service.VISA:
        Echeance.objects.create(
            dossier=dossier,
            type=TypeEcheance.DEPOT_VISA,
            date=dossier.date_voyage - timedelta(days=21),
            action='Déposer le dossier de visa',
            responsable=dossier.agent,
        )
    tracer(dossier, utilisateur, 'Dossier créé')
    return dossier


@transaction.atomic
def ajouter_reservation(donnees, utilisateur):
    reservation = Reservation.objects.create(**donnees)
    dossier = reservation.dossier
    if dossier.etape < 5:
        dossier.etape = 5
        dossier.save(update_fields=['etape'])
    tracer(dossier, utilisateur, f'Réservation ajoutée · {reservation.fournisseur}')
    return reservation


def avertissements_paiement(dossier, montant, type_versement):
    avertissements = []
    if type_versement == TypeVersement.ACOMPTE and montant < dossier.montant_total / 2:
        avertissements.append(f"L'acompte est inférieur à 50 % du montant total ({fcfa(dossier.montant_total)}).")
    reste = reste_a_payer(dossier)
    if montant > reste:
        avertissements.append(f'Le montant dépasse le reste à payer. Montant payé en trop : {fcfa(montant - reste)}.')
    return avertissements


@transaction.atomic
def enregistrer_paiement(donnees, utilisateur):
    dossier = Dossier.objects.select_for_update().get(pk=donnees['dossier'].pk)
    avertissements = avertissements_paiement(dossier, donnees['montant'], donnees['type'])
    paiement = Paiement.objects.create(numero_recu=prochain_numero_recu(), utilisateur=utilisateur, **donnees)
    if dossier.etape < 4:
        dossier.etape = 4
        dossier.save(update_fields=['etape'])
    if dossier.service == Service.VISA and paiement.moyen == MoyenPaiement.ESPECES:
        client = dossier.client
        DechargeVisa.objects.create(
            paiement=paiement,
            lieu='Abidjan',
            date_signature=paiement.date,
            montant_verse=paiement.montant,
            nom_payeur=f'{client.civilite} {nom_client(client)}',
            piece_identite=f'{client.type_piece} n° {client.numero_piece}',
            nom_candidat=nom_client(client),
            destination_visa=f'{dossier.pays} · {dossier.ville}',
            nombre_exemplaires=2,
        )
    tracer(dossier, utilisateur, f'{paiement.type} enregistré · {paiement.numero_recu} · {fcfa(paiement.montant)}')
    return paiement, avertissements


def changer_etape(dossier, etape, utilisateur):
    dossier.etape = etape
    dossier.save(update_fields=['etape'])
    tracer(dossier, utilisateur, f'Étape : {etape}. {ETAPES[etape - 1]}')
    return dossier


def basculer_piece(piece, utilisateur):
    if piece.statut == StatutPiece.RECUE:
        piece.statut = StatutPiece.MANQUANTE
        piece.date_reception = None
        action = f'Pièce marquée manquante · {piece.nom}'
    else:
        piece.statut = StatutPiece.RECUE
        piece.date_reception = timezone.localdate()
        action = f'Pièce reçue · {piece.nom}'
    piece.save(update_fields=['statut', 'date_reception'])
    tracer(piece.dossier, utilisateur, action)
    return piece


def basculer_echeance(echeance, utilisateur):
    echeance.traitee = not echeance.traitee
    echeance.save(update_fields=['traitee'])
    etat = 'effectuée' if echeance.traitee else 'rouverte'
    tracer(echeance.dossier, utilisateur, f'{echeance.type} {etat} · {echeance.action}')
    return echeance


def ajouter_relance(dossier, date, action, responsable, utilisateur):
    relance = Echeance.objects.create(
        dossier=dossier,
        type=TypeEcheance.RELANCE,
        date=date,
        action=action,
        responsable=responsable,
    )
    tracer(dossier, utilisateur, f'Relance prévue le {date_fr(date)} · {action}')
    return relance


def identifiant_libre(identifiant, sauf=None):
    requete = Utilisateur.objects.filter(username__iexact=identifiant.strip())
    if sauf is not None:
        requete = requete.exclude(pk=sauf.pk)
    return not requete.exists()


def doublon_telephone(telephone, sauf=None):
    cible = ''.join(telephone.split())
    clients = Client.objects.all()
    if sauf is not None:
        clients = clients.exclude(pk=sauf.pk)
    return any(''.join(c.telephone.split()) == cible for c in clients)
