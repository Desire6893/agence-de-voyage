import re

from rest_framework import serializers

from . import services
from .models import (
    ETAPES,
    Client,
    DechargeVisa,
    Dossier,
    Echeance,
    Historique,
    ModelePiece,
    Paiement,
    Piece,
    Reservation,
    Role,
    Utilisateur,
)


class UtilisateurSerializer(serializers.ModelSerializer):
    identifiant = serializers.CharField(source='username')
    etat = serializers.SerializerMethodField()
    mot_de_passe = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = Utilisateur
        fields = ['id', 'identifiant', 'nom', 'email', 'role', 'etat', 'mot_de_passe']

    def get_etat(self, obj):
        return 'actif' if obj.is_active else 'inactif'

    def validate_identifiant(self, valeur):
        valeur = valeur.strip()
        if not re.fullmatch(r'[a-zA-Z0-9._-]{3,}', valeur):
            raise serializers.ValidationError("L'identifiant doit avoir au moins 3 caractères : lettres sans accent, chiffres, point, tiret.")
        if not services.identifiant_libre(valeur, sauf=self.instance):
            raise serializers.ValidationError('Cet identifiant est déjà utilisé.')
        return valeur

    def validate(self, donnees):
        if self.instance is None and not donnees.get('mot_de_passe'):
            raise serializers.ValidationError({'mot_de_passe': 'Le mot de passe est obligatoire (8 caractères minimum).'})
        return donnees

    def create(self, donnees):
        mot_de_passe = donnees.pop('mot_de_passe')
        utilisateur = Utilisateur(**donnees)
        utilisateur.set_password(mot_de_passe)
        utilisateur.save()
        return utilisateur

    def update(self, instance, donnees):
        donnees.pop('mot_de_passe', None)
        return super().update(instance, donnees)


class ConnexionSerializer(serializers.Serializer):
    identifiant = serializers.CharField()
    mot_de_passe = serializers.CharField()


class ConnexionReponseSerializer(serializers.Serializer):
    acces = serializers.CharField()
    rafraichissement = serializers.CharField()
    utilisateur = UtilisateurSerializer()


class ChangerMotDePasseSerializer(serializers.Serializer):
    actuel = serializers.CharField()
    nouveau = serializers.CharField(min_length=8)
    confirmation = serializers.CharField()

    def validate(self, donnees):
        if donnees['nouveau'] != donnees['confirmation']:
            raise serializers.ValidationError({'confirmation': 'Les deux nouveaux mots de passe ne sont pas identiques.'})
        return donnees


class ClientSerializer(serializers.ModelSerializer):
    nombre_dossiers = serializers.SerializerMethodField()
    reste_a_payer = serializers.SerializerMethodField()
    doublon_telephone = serializers.SerializerMethodField()

    class Meta:
        model = Client
        fields = [
            'id', 'civilite', 'nom', 'prenom', 'telephone', 'email', 'type_piece', 'numero_piece',
            'accepte_rappels', 'date_creation', 'nombre_dossiers', 'reste_a_payer', 'doublon_telephone',
        ]
        read_only_fields = ['date_creation']

    def get_nombre_dossiers(self, obj):
        return obj.dossiers.count()

    def get_reste_a_payer(self, obj):
        return services.reste_client(obj)

    def get_doublon_telephone(self, obj):
        return services.doublon_telephone(obj.telephone, sauf=obj)

    def validate_telephone(self, valeur):
        valeur = valeur.strip()
        if not re.fullmatch(r'[0-9+ ]{8,}', valeur):
            raise serializers.ValidationError('Numéro de téléphone invalide.')
        return valeur

    def validate(self, donnees):
        for champ in ['nom', 'prenom', 'email', 'numero_piece']:
            if champ in donnees and isinstance(donnees[champ], str):
                donnees[champ] = donnees[champ].strip()
        return donnees


class ReservationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reservation
        fields = ['id', 'dossier', 'type', 'fournisseur', 'date_debut', 'date_fin', 'montant', 'etat']

    def validate_montant(self, valeur):
        if valeur < 0:
            raise serializers.ValidationError('Le montant ne peut pas être négatif.')
        return valeur

    def validate(self, donnees):
        debut = donnees.get('date_debut', getattr(self.instance, 'date_debut', None))
        fin = donnees.get('date_fin', getattr(self.instance, 'date_fin', None))
        if fin is None and debut is not None and self.instance is None:
            donnees['date_fin'] = debut
            fin = debut
        if debut and fin and fin < debut:
            raise serializers.ValidationError({'date_fin': 'La date de fin est avant la date de début.'})
        return donnees


class DechargeSerializer(serializers.ModelSerializer):
    numero_recu = serializers.CharField(source='paiement.numero_recu', read_only=True)
    dossier = serializers.IntegerField(source='paiement.dossier_id', read_only=True)
    reste_apres = serializers.SerializerMethodField()
    montant_total_dossier = serializers.DecimalField(source='paiement.dossier.montant_total', max_digits=14, decimal_places=0, read_only=True)

    class Meta:
        model = DechargeVisa
        fields = [
            'id', 'paiement', 'numero_recu', 'dossier', 'lieu', 'date_signature', 'montant_verse', 'nom_payeur',
            'piece_identite', 'nom_candidat', 'destination_visa', 'nombre_exemplaires', 'montant_total_dossier', 'reste_apres',
        ]

    def get_reste_apres(self, obj):
        return services.reste_apres_paiement(obj.paiement)


class PaiementSerializer(serializers.ModelSerializer):
    dossier_numero = serializers.CharField(source='dossier.numero', read_only=True)
    client_nom = serializers.SerializerMethodField()
    utilisateur_nom = serializers.CharField(source='utilisateur.nom', read_only=True)
    a_decharge = serializers.SerializerMethodField()
    reste_apres = serializers.SerializerMethodField()

    class Meta:
        model = Paiement
        fields = [
            'id', 'dossier', 'dossier_numero', 'client_nom', 'montant', 'date', 'moyen', 'type', 'numero_recu',
            'utilisateur', 'utilisateur_nom', 'date_heure_saisie', 'a_decharge', 'reste_apres',
        ]
        read_only_fields = ['numero_recu', 'utilisateur', 'date_heure_saisie']

    def get_client_nom(self, obj):
        return services.nom_client(obj.dossier.client)

    def get_a_decharge(self, obj):
        return DechargeVisa.objects.filter(paiement=obj).exists()

    def get_reste_apres(self, obj):
        return services.reste_apres_paiement(obj)

    def validate_montant(self, valeur):
        if valeur <= 0:
            raise serializers.ValidationError('Le montant doit être supérieur à 0.')
        return valeur


class PieceSerializer(serializers.ModelSerializer):
    nom = serializers.CharField(source='modele.nom', read_only=True)
    dossier_numero = serializers.CharField(source='dossier.numero', read_only=True)

    class Meta:
        model = Piece
        fields = ['id', 'dossier', 'dossier_numero', 'modele', 'nom', 'statut', 'date_reception']
        read_only_fields = fields


class EcheanceSerializer(serializers.ModelSerializer):
    dossier_numero = serializers.CharField(source='dossier.numero', read_only=True)
    responsable_nom = serializers.CharField(source='responsable.nom', read_only=True)

    class Meta:
        model = Echeance
        fields = ['id', 'dossier', 'dossier_numero', 'type', 'date', 'action', 'responsable', 'responsable_nom', 'traitee']
        read_only_fields = ['type', 'traitee']

    def validate_responsable(self, valeur):
        if not valeur.is_active or valeur.role == Role.COMPTABLE:
            raise serializers.ValidationError('Le responsable doit être un compte actif (directrice ou agent).')
        return valeur

    def validate_action(self, valeur):
        valeur = valeur.strip()
        if not valeur:
            raise serializers.ValidationError("L'action est obligatoire.")
        return valeur


class HistoriqueSerializer(serializers.ModelSerializer):
    utilisateur_nom = serializers.SerializerMethodField()

    class Meta:
        model = Historique
        fields = ['id', 'dossier', 'utilisateur', 'utilisateur_nom', 'action', 'date_heure']

    def get_utilisateur_nom(self, obj):
        return obj.utilisateur.nom if obj.utilisateur else 'Système (rappel automatique)'


class ModelePieceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ModelePiece
        fields = ['id', 'nom', 'service', 'pays']


class DossierSerializer(serializers.ModelSerializer):
    client_nom = serializers.SerializerMethodField()
    agent_nom = serializers.CharField(source='agent.nom', read_only=True)
    etape_libelle = serializers.SerializerMethodField()
    total_paye = serializers.SerializerMethodField()
    reste_a_payer = serializers.SerializerMethodField()
    trop_percu = serializers.SerializerMethodField()

    class Meta:
        model = Dossier
        fields = [
            'id', 'numero', 'client', 'client_nom', 'service', 'pays', 'ville', 'date_voyage', 'montant_total',
            'agent', 'agent_nom', 'etape', 'etape_libelle', 'date_creation', 'total_paye', 'reste_a_payer', 'trop_percu',
        ]
        read_only_fields = ['numero', 'etape', 'date_creation']

    def get_client_nom(self, obj):
        return services.nom_client(obj.client)

    def get_etape_libelle(self, obj):
        return f'{obj.etape}. {ETAPES[obj.etape - 1]}'

    def get_total_paye(self, obj):
        return services.total_paye(obj)

    def get_reste_a_payer(self, obj):
        return services.reste_a_payer(obj)

    def get_trop_percu(self, obj):
        return services.trop_percu(obj)

    def validate_montant_total(self, valeur):
        if valeur <= 0:
            raise serializers.ValidationError('Le montant total doit être supérieur à 0.')
        return valeur

    def validate_agent(self, valeur):
        if not valeur.is_active or valeur.role == Role.COMPTABLE:
            raise serializers.ValidationError("L'agent responsable doit être un compte actif (agent ou directrice).")
        return valeur

    def validate_ville(self, valeur):
        valeur = valeur.strip()
        if not valeur:
            raise serializers.ValidationError('La ville est obligatoire.')
        return valeur


class DossierDetailSerializer(DossierSerializer):
    client_detail = ClientSerializer(source='client', read_only=True)
    pourcentage_paye = serializers.SerializerMethodField()
    paiements = PaiementSerializer(many=True, read_only=True)
    reservations = ReservationSerializer(many=True, read_only=True)
    pieces = PieceSerializer(many=True, read_only=True)
    echeances = EcheanceSerializer(many=True, read_only=True)
    historique = HistoriqueSerializer(source='historiques', many=True, read_only=True)

    class Meta(DossierSerializer.Meta):
        fields = DossierSerializer.Meta.fields + [
            'client_detail', 'pourcentage_paye', 'paiements', 'reservations', 'pieces', 'echeances', 'historique',
        ]

    def get_pourcentage_paye(self, obj):
        if not obj.montant_total:
            return 0
        return min(100, round(services.total_paye(obj) / obj.montant_total * 100))


class ChangerEtapeSerializer(serializers.Serializer):
    etape = serializers.IntegerField(min_value=1, max_value=7)
