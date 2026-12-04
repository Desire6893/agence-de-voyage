from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import Destinataire, Dossier, RappelEnvoye, Role, StatutPiece, Utilisateur
from .services import date_fr, fcfa, nom_client, reste_a_payer, tracer

PALIERS = (7, 3, 1)


def quand(palier):
    return 'demain' if palier == 1 else f'dans {palier} jours'


def adresses_agence(dossier):
    adresses = []
    if dossier.agent.is_active and dossier.agent.email:
        adresses.append(dossier.agent.email)
    for directrice in Utilisateur.objects.filter(role=Role.DIRECTRICE, is_active=True).exclude(email=''):
        adresses.append(directrice.email)
    if settings.EMAIL_AGENCE:
        adresses.append(settings.EMAIL_AGENCE)
    uniques = []
    for adresse in adresses:
        if adresse.lower() not in [a.lower() for a in uniques]:
            uniques.append(adresse)
    return uniques


def message_agence(dossier, palier):
    client = dossier.client
    manquantes = [p.nom for p in dossier.pieces.select_related('modele').filter(statut=StatutPiece.MANQUANTE)]
    sujet = f'Rappel : départ du dossier {dossier.numero} {quand(palier)}'
    lignes = [
        'Bonjour,',
        '',
        f'Le client {client.civilite} {nom_client(client)} part {quand(palier)} ({date_fr(dossier.date_voyage)}).',
        '',
        f'Dossier : {dossier.numero} – {dossier.service} {dossier.pays} · {dossier.ville}',
        f'Téléphone du client : {client.telephone}',
        f'Agent responsable : {dossier.agent.nom}',
        f'Reste à payer : {fcfa(reste_a_payer(dossier))}',
        f"Pièces manquantes : {', '.join(manquantes) if manquantes else 'aucune'}",
        '',
        "Message automatique de l'application Adjoba Travel.",
    ]
    return sujet, '\n'.join(lignes)


def message_client(dossier, palier):
    client = dossier.client
    sujet = f'Adjoba Travel : votre départ {quand(palier)}'
    lignes = [
        f'Bonjour {client.civilite} {nom_client(client)},',
        '',
        f'Adjoba Travel vous rappelle votre départ pour {dossier.ville} ({dossier.pays}) le {date_fr(dossier.date_voyage)}.',
    ]
    reste = reste_a_payer(dossier)
    if reste > 0:
        lignes.append(f'Il reste {fcfa(reste)} à régler à l\'agence avant le départ.')
    lignes += [
        "Pour toute question, contactez l'agence.",
        '',
        'Bon voyage !',
        "L'équipe Adjoba Travel",
    ]
    return sujet, '\n'.join(lignes)


def envoyer(dossier, palier, destinataire, adresse, sujet, texte):
    if RappelEnvoye.objects.filter(dossier=dossier, palier=palier, adresse__iexact=adresse).exists():
        return False
    send_mail(sujet, texte, settings.DEFAULT_FROM_EMAIL, [adresse], fail_silently=False)
    RappelEnvoye.objects.create(dossier=dossier, palier=palier, destinataire=destinataire, adresse=adresse)
    return True


def envoyer_rappels(aujourdhui=None):
    aujourdhui = aujourdhui or timezone.localdate()
    envoyes = 0
    erreurs = []
    for palier in PALIERS:
        dossiers = Dossier.objects.select_related('client', 'agent').filter(date_voyage=aujourdhui + timedelta(days=palier))
        for dossier in dossiers:
            noms = []
            sujet, texte = message_agence(dossier, palier)
            for adresse in adresses_agence(dossier):
                try:
                    if envoyer(dossier, palier, Destinataire.AGENCE, adresse, sujet, texte):
                        envoyes += 1
                        noms.append('agence')
                except Exception as erreur:
                    erreurs.append(f'{dossier.numero} · {adresse} : {erreur}')
            client = dossier.client
            if client.email and client.accepte_rappels:
                sujet, texte = message_client(dossier, palier)
                try:
                    if envoyer(dossier, palier, Destinataire.CLIENT, client.email, sujet, texte):
                        envoyes += 1
                        noms.append('client')
                except Exception as erreur:
                    erreurs.append(f'{dossier.numero} · {client.email} : {erreur}')
            if noms:
                cibles = ' et '.join(sorted(set(noms)))
                tracer(dossier, None, f'Rappel automatique J-{palier} envoyé ({cibles})')
    return envoyes, erreurs
