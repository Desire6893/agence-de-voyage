from datetime import datetime, time, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from agence.models import (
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
    Role,
    StatutPiece,
    Utilisateur,
)

MOT_DE_PASSE = 'adjoba2026'


class Command(BaseCommand):
    help = 'Charge les données de démonstration (4 comptes, 3 clients, 3 dossiers, paiements, pièces, échéances).'

    def add_arguments(self, parser):
        parser.add_argument('--reinitialiser', action='store_true', help='Efface toutes les données avant de recharger.')

    @transaction.atomic
    def handle(self, *args, **options):
        if options['reinitialiser']:
            RappelEnvoye.objects.all().delete()
            Historique.objects.all().delete()
            DechargeVisa.objects.all().delete()
            Paiement.objects.all().delete()
            Reservation.objects.all().delete()
            Piece.objects.all().delete()
            Echeance.objects.all().delete()
            Dossier.objects.all().delete()
            Client.objects.all().delete()
            ModelePiece.objects.all().delete()
            Utilisateur.objects.all().delete()
        elif Utilisateur.objects.exists():
            self.stdout.write(self.style.WARNING('Des données existent déjà. Utilisez --reinitialiser pour tout recharger.'))
            return

        j = timezone.localdate()

        def d(n):
            return j + timedelta(days=n)

        def h(n, heure, minute):
            return timezone.make_aware(datetime.combine(d(n), time(heure, minute)))

        def compte(identifiant, nom, role, actif=True):
            u = Utilisateur(username=identifiant, nom=nom, role=role, is_active=actif, email=f'{identifiant}@adjoba-travel.ci')
            if role == Role.DIRECTRICE:
                u.is_staff = True
                u.is_superuser = True
            u.set_password(MOT_DE_PASSE)
            u.save()
            return u

        directrice = compte('directrice', 'Directrice', Role.DIRECTRICE)
        agent1 = compte('agent.1', 'Agent 1', Role.AGENT)
        agent2 = compte('agent.2', 'Agent 2', Role.AGENT, actif=False)
        comptable = compte('comptable', 'Comptable', Role.COMPTABLE)

        c1 = Client.objects.create(civilite='Mr', nom='Client exemple', prenom='1', telephone='07 00 00 00 01', email='client.exemple1@exemple.ci', type_piece='Passeport', numero_piece='EX-PASS-0001', date_creation=d(-12))
        c2 = Client.objects.create(civilite='Mme', nom='Client exemple', prenom='2', telephone='07 00 00 00 02', email='client.exemple2@exemple.ci', type_piece='CNI', numero_piece='EX-CNI-0002', date_creation=d(-20))
        c3 = Client.objects.create(civilite='Mlle', nom='Client exemple', prenom='3', telephone='07 00 00 00 03', email='client.exemple3@exemple.ci', type_piece='Passeport', numero_piece='EX-PASS-0003', date_creation=d(-25))

        d1 = Dossier.objects.create(numero='0001', client=c1, service='Visa', pays='Canada', ville='Montréal', date_voyage=d(14), montant_total=800000, agent=agent1, etape=6, date_creation=d(-12))
        d2 = Dossier.objects.create(numero='0002', client=c2, service='Billet', pays='France', ville='Paris', date_voyage=d(3), montant_total=500000, agent=agent1, etape=5, date_creation=d(-20))
        d3 = Dossier.objects.create(numero='0003', client=c3, service='Visa', pays='France', ville='Paris', date_voyage=d(30), montant_total=650000, agent=agent2, etape=6, date_creation=d(-25))

        Reservation.objects.create(dossier=d1, type='Hôtel', fournisseur='Hôtel Montréal', date_debut=d(14), date_fin=d(21), montant=180000, etat='Confirmée')
        Reservation.objects.create(dossier=d2, type='Billet', fournisseur='Air France', date_debut=d(3), date_fin=d(17), montant=420000, etat='Confirmée')

        Paiement.objects.create(dossier=d3, montant=325000, date=d(-24), moyen='Virement', type='Acompte', numero_recu='R-000121', utilisateur=comptable, date_heure_saisie=h(-24, 9, 40))
        Paiement.objects.create(dossier=d3, montant=325000, date=d(-6), moyen='Wave / Mobile Money', type='Solde', numero_recu='R-000122', utilisateur=comptable, date_heure_saisie=h(-6, 15, 10))
        Paiement.objects.create(dossier=d2, montant=250000, date=d(-19), moyen='Wave / Mobile Money', type='Acompte', numero_recu='R-000123', utilisateur=agent1, date_heure_saisie=h(-19, 11, 5))
        p4 = Paiement.objects.create(dossier=d1, montant=300000, date=d(-10), moyen='Espèces', type='Acompte', numero_recu='R-000124', utilisateur=comptable, date_heure_saisie=h(-10, 10, 30))

        DechargeVisa.objects.create(paiement=p4, lieu='Abidjan', date_signature=d(-10), montant_verse=300000, nom_payeur='Mr Client exemple 1', piece_identite='Passeport n° EX-PASS-0001', nom_candidat='Client exemple 1', destination_visa='Canada · Montréal', nombre_exemplaires=2)

        modeles = {}
        for nom, service, pays in [
            ('Passeport', 'Visa', 'Canada'), ("Photo d'identité", 'Visa', 'Canada'), ('Attestation de travail', 'Visa', 'Canada'), ('Relevés bancaires', 'Visa', 'Canada'),
            ('Passeport', 'Visa', 'France'), ("Photo d'identité", 'Visa', 'France'), ('Relevés bancaires', 'Visa', 'France'), ('Assurance voyage', 'Visa', 'France'),
            ('Passeport', 'Visa', '*'), ("Photo d'identité", 'Visa', '*'), ('Passeport', 'Billet', '*'), ("Pièce d'identité", 'Hôtel', '*'),
            ("Pièce d'identité", 'Circuit', '*'), ('Carnet de vaccination', 'Circuit', '*'),
        ]:
            modeles[(nom, service, pays)] = ModelePiece.objects.create(nom=nom, service=service, pays=pays)

        def piece(dossier, cle, recue_le=None):
            Piece.objects.create(dossier=dossier, modele=modeles[cle], statut=StatutPiece.RECUE if recue_le is not None else StatutPiece.MANQUANTE, date_reception=recue_le)

        piece(d1, ('Passeport', 'Visa', 'Canada'), d(-12))
        piece(d1, ("Photo d'identité", 'Visa', 'Canada'), d(-12))
        piece(d1, ('Attestation de travail', 'Visa', 'Canada'))
        piece(d1, ('Relevés bancaires', 'Visa', 'Canada'), d(-9))
        piece(d2, ('Passeport', 'Billet', '*'), d(-20))
        piece(d3, ('Passeport', 'Visa', 'France'), d(-25))
        piece(d3, ("Photo d'identité", 'Visa', 'France'), d(-25))
        piece(d3, ('Relevés bancaires', 'Visa', 'France'))
        piece(d3, ('Assurance voyage', 'Visa', 'France'), d(-8))

        for dossier, type_, jour, action, responsable, traitee in [
            (d1, 'Dépôt visa', d(2), 'Déposer le dossier de visa', agent1, False),
            (d1, 'Limite de paiement', d(7), 'Solde de 500 000 FCFA à payer', comptable, False),
            (d1, 'Départ', d(14), 'Départ du client', agent1, False),
            (d2, 'Limite de paiement', d(1), 'Solde de 250 000 FCFA à payer', comptable, False),
            (d2, 'Départ', d(3), 'Départ du client', agent1, False),
            (d3, 'Dépôt visa', d(10), 'Déposer le dossier de visa', agent2, False),
            (d3, 'Départ', d(30), 'Départ du client', agent2, False),
            (d1, 'Relance', j, "Demander l'attestation de travail", agent1, False),
            (d3, 'Relance', d(1), 'Demander les relevés bancaires', agent2, False),
            (d2, 'Relance', d(-1), 'Confirmer le départ', agent1, True),
        ]:
            Echeance.objects.create(dossier=dossier, type=type_, date=jour, action=action, responsable=responsable, traitee=traitee)

        for dossier, utilisateur, action, quand in [
            (d1, directrice, 'Dossier créé', h(-12, 9, 15)),
            (d1, comptable, 'Acompte enregistré · R-000124', h(-10, 10, 30)),
            (d1, agent1, 'Réservation ajoutée · Hôtel Montréal', h(-10, 11, 0)),
            (d2, agent1, 'Dossier créé', h(-20, 10, 0)),
            (d2, agent1, 'Acompte enregistré · R-000123', h(-19, 11, 5)),
            (d3, agent2, 'Dossier créé', h(-25, 8, 45)),
            (d3, comptable, 'Acompte enregistré · R-000121', h(-24, 9, 40)),
            (d3, comptable, 'Solde enregistré · R-000122', h(-6, 15, 10)),
        ]:
            Historique.objects.create(dossier=dossier, utilisateur=utilisateur, action=action, date_heure=quand)

        self.stdout.write(self.style.SUCCESS('Données de démonstration chargées. Comptes : directrice, agent.1, agent.2 (désactivé), comptable – mot de passe adjoba2026.'))
