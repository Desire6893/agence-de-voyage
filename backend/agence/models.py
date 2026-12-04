from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

ETAPES = [
    'Contact',
    'Besoin noté',
    'Devis',
    'Acompte',
    'Réservation',
    'Pièces',
    'Remise et départ',
]


class Role(models.TextChoices):
    DIRECTRICE = 'directrice', 'Directrice'
    AGENT = 'agent', 'Agent'
    COMPTABLE = 'comptable', 'Comptable'


class Service(models.TextChoices):
    VISA = 'Visa', 'Visa'
    BILLET = 'Billet', 'Billet'
    HOTEL = 'Hôtel', 'Hôtel'
    CIRCUIT = 'Circuit', 'Circuit'


class TypeReservation(models.TextChoices):
    VISA = 'Visa', 'Visa'
    BILLET = 'Billet', 'Billet'
    HOTEL = 'Hôtel', 'Hôtel'
    CIRCUIT = 'Circuit', 'Circuit'
    AUTRE = 'Autre', 'Autre'


class EtatReservation(models.TextChoices):
    EN_ATTENTE = 'En attente', 'En attente'
    CONFIRMEE = 'Confirmée', 'Confirmée'
    ANNULEE = 'Annulée', 'Annulée'


class MoyenPaiement(models.TextChoices):
    ESPECES = 'Espèces', 'Espèces'
    MOBILE = 'Wave / Mobile Money', 'Wave / Mobile Money'
    VIREMENT = 'Virement', 'Virement'


class TypeVersement(models.TextChoices):
    ACOMPTE = 'Acompte', 'Acompte'
    VERSEMENT = 'Versement', 'Versement'
    SOLDE = 'Solde', 'Solde'


class StatutPiece(models.TextChoices):
    RECUE = 'reçue', 'Reçue'
    MANQUANTE = 'manquante', 'Manquante'


class TypeEcheance(models.TextChoices):
    LIMITE_PAIEMENT = 'Limite de paiement', 'Limite de paiement'
    DEPOT_VISA = 'Dépôt visa', 'Dépôt visa'
    DEPART = 'Départ', 'Départ'
    RELANCE = 'Relance', 'Relance'


class Civilite(models.TextChoices):
    MR = 'Mr', 'Mr'
    MME = 'Mme', 'Mme'
    MLLE = 'Mlle', 'Mlle'


class Destinataire(models.TextChoices):
    AGENCE = 'agence', 'Agence'
    CLIENT = 'client', 'Client'


class Utilisateur(AbstractUser):
    nom = models.CharField(max_length=100)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.AGENT)

    class Meta:
        verbose_name = 'utilisateur'
        ordering = ['id']

    def __str__(self):
        return f'{self.nom} ({self.username})'


class Client(models.Model):
    civilite = models.CharField(max_length=4, choices=Civilite.choices, default=Civilite.MR)
    nom = models.CharField(max_length=100)
    prenom = models.CharField(max_length=100, blank=True)
    telephone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    type_piece = models.CharField(max_length=50, default='Passeport')
    numero_piece = models.CharField(max_length=50)
    accepte_rappels = models.BooleanField(default=True)
    date_creation = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ['-id']

    def __str__(self):
        return f'{self.nom} {self.prenom}'.strip()


class Dossier(models.Model):
    numero = models.CharField(max_length=10, unique=True)
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name='dossiers')
    service = models.CharField(max_length=20, choices=Service.choices)
    pays = models.CharField(max_length=60)
    ville = models.CharField(max_length=60)
    date_voyage = models.DateField()
    montant_total = models.DecimalField(max_digits=14, decimal_places=0)
    agent = models.ForeignKey(Utilisateur, on_delete=models.PROTECT, related_name='dossiers_geres')
    etape = models.PositiveSmallIntegerField(default=2, validators=[MinValueValidator(1), MaxValueValidator(7)])
    date_creation = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ['-numero']

    def __str__(self):
        return f'{self.numero} – {self.service} {self.pays}'


class Reservation(models.Model):
    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name='reservations')
    type = models.CharField(max_length=20, choices=TypeReservation.choices)
    fournisseur = models.CharField(max_length=120)
    date_debut = models.DateField()
    date_fin = models.DateField(null=True, blank=True)
    montant = models.DecimalField(max_digits=14, decimal_places=0)
    etat = models.CharField(max_length=20, choices=EtatReservation.choices, default=EtatReservation.EN_ATTENTE)

    class Meta:
        ordering = ['date_debut', 'id']

    def __str__(self):
        return f'{self.type} · {self.fournisseur}'


class Paiement(models.Model):
    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name='paiements')
    montant = models.DecimalField(max_digits=14, decimal_places=0)
    date = models.DateField(default=timezone.localdate)
    moyen = models.CharField(max_length=30, choices=MoyenPaiement.choices)
    type = models.CharField(max_length=20, choices=TypeVersement.choices)
    numero_recu = models.CharField(max_length=12, unique=True)
    utilisateur = models.ForeignKey(Utilisateur, on_delete=models.PROTECT, related_name='paiements_enregistres')
    date_heure_saisie = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-date_heure_saisie', '-id']

    def __str__(self):
        return self.numero_recu


class DechargeVisa(models.Model):
    paiement = models.OneToOneField(Paiement, on_delete=models.CASCADE, related_name='decharge')
    lieu = models.CharField(max_length=60, default='Abidjan')
    date_signature = models.DateField(default=timezone.localdate)
    montant_verse = models.DecimalField(max_digits=14, decimal_places=0)
    nom_payeur = models.CharField(max_length=150)
    piece_identite = models.CharField(max_length=120)
    nom_candidat = models.CharField(max_length=150)
    destination_visa = models.CharField(max_length=120)
    nombre_exemplaires = models.PositiveSmallIntegerField(default=2)

    class Meta:
        verbose_name = 'décharge de visa'
        verbose_name_plural = 'décharges de visa'

    def __str__(self):
        return f'Décharge {self.paiement.numero_recu}'


class ModelePiece(models.Model):
    nom = models.CharField(max_length=100)
    service = models.CharField(max_length=20, choices=Service.choices)
    pays = models.CharField(max_length=60, default='*')

    class Meta:
        ordering = ['service', 'pays', 'id']
        constraints = [models.UniqueConstraint(fields=['nom', 'service', 'pays'], name='modele_piece_unique')]

    def __str__(self):
        return f'{self.nom} ({self.service} · {self.pays})'


class Piece(models.Model):
    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name='pieces')
    modele = models.ForeignKey(ModelePiece, on_delete=models.PROTECT, related_name='pieces')
    statut = models.CharField(max_length=20, choices=StatutPiece.choices, default=StatutPiece.MANQUANTE)
    date_reception = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['dossier', 'id']

    @property
    def nom(self):
        return self.modele.nom

    def __str__(self):
        return f'{self.nom} · {self.dossier.numero}'


class Echeance(models.Model):
    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name='echeances')
    type = models.CharField(max_length=30, choices=TypeEcheance.choices)
    date = models.DateField()
    action = models.CharField(max_length=200)
    responsable = models.ForeignKey(Utilisateur, on_delete=models.PROTECT, related_name='echeances')
    traitee = models.BooleanField(default=False)

    class Meta:
        ordering = ['date', 'id']

    def __str__(self):
        return f'{self.type} · {self.dossier.numero} · {self.date}'


class Historique(models.Model):
    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name='historiques')
    utilisateur = models.ForeignKey(Utilisateur, on_delete=models.PROTECT, related_name='historiques', null=True, blank=True)
    action = models.CharField(max_length=255)
    date_heure = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-date_heure', '-id']

    def __str__(self):
        return f'{self.dossier.numero} · {self.action}'


class RappelEnvoye(models.Model):
    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name='rappels')
    palier = models.PositiveSmallIntegerField()
    destinataire = models.CharField(max_length=10, choices=Destinataire.choices)
    adresse = models.EmailField()
    date_envoi = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = 'rappel envoyé'
        verbose_name_plural = 'rappels envoyés'
        ordering = ['-date_envoi']
        constraints = [models.UniqueConstraint(fields=['dossier', 'palier', 'adresse'], name='rappel_unique')]

    def __str__(self):
        return f'J-{self.palier} · {self.dossier.numero} · {self.adresse}'
