from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from . import services
from .models import (
    ETAPES,
    Client,
    DechargeVisa,
    Dossier,
    Echeance,
    ModelePiece,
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
from .permissions import EstDirectrice, PeutCreer, TousLesRoles
from .serializers import (
    ChangerEtapeSerializer,
    ChangerMotDePasseSerializer,
    ClientSerializer,
    ConnexionReponseSerializer,
    ConnexionSerializer,
    DechargeSerializer,
    DossierDetailSerializer,
    DossierSerializer,
    EcheanceSerializer,
    ModelePieceSerializer,
    PaiementSerializer,
    PieceSerializer,
    ReservationSerializer,
    UtilisateurSerializer,
)

MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']


def oui(valeur):
    return str(valeur).lower() in ['1', 'true', 'oui']


class ConnexionView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @swagger_auto_schema(
        operation_summary="Se connecter avec l'identifiant et le mot de passe",
        request_body=ConnexionSerializer,
        responses={200: ConnexionReponseSerializer, 401: 'Identifiant ou mot de passe incorrect', 403: 'Compte désactivé'},
        tags=['Connexion'],
    )
    def post(self, request):
        donnees = ConnexionSerializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        identifiant = donnees.validated_data['identifiant'].strip()
        utilisateur = Utilisateur.objects.filter(username__iexact=identifiant).first()
        if not utilisateur or not utilisateur.check_password(donnees.validated_data['mot_de_passe']):
            return Response({'detail': 'Identifiant ou mot de passe incorrect.'}, status=status.HTTP_401_UNAUTHORIZED)
        if not utilisateur.is_active:
            return Response({'detail': 'Ce compte est désactivé. Contactez la directrice.'}, status=status.HTTP_403_FORBIDDEN)
        utilisateur.last_login = timezone.now()
        utilisateur.save(update_fields=['last_login'])
        jeton = RefreshToken.for_user(utilisateur)
        return Response({
            'acces': str(jeton.access_token),
            'rafraichissement': str(jeton),
            'utilisateur': UtilisateurSerializer(utilisateur).data,
        })


class MoiView(APIView):
    @swagger_auto_schema(operation_summary='Voir le compte connecté', responses={200: UtilisateurSerializer}, tags=['Connexion'])
    def get(self, request):
        return Response(UtilisateurSerializer(request.user).data)


class ChangerMotDePasseView(APIView):
    @swagger_auto_schema(operation_summary='Changer mon mot de passe', request_body=ChangerMotDePasseSerializer, tags=['Connexion'])
    def post(self, request):
        donnees = ChangerMotDePasseSerializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        if not request.user.check_password(donnees.validated_data['actuel']):
            raise ValidationError({'actuel': 'Le mot de passe actuel est incorrect.'})
        request.user.set_password(donnees.validated_data['nouveau'])
        request.user.save()
        return Response({'detail': 'Mot de passe modifié.'})


class UtilisateurViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    queryset = Utilisateur.objects.all().order_by('id')
    serializer_class = UtilisateurSerializer
    permission_classes = [EstDirectrice]

    def get_permissions(self):
        if self.action == 'agents':
            return [TousLesRoles()]
        return super().get_permissions()

    @swagger_auto_schema(operation_summary='Liste des agents actifs (pour choisir le responsable d\'un dossier ou d\'une relance)', tags=['utilisateurs'])
    @action(detail=False, methods=['get'])
    def agents(self, request):
        comptes = Utilisateur.objects.filter(is_active=True).exclude(role=Role.COMPTABLE).order_by('id')
        return Response(UtilisateurSerializer(comptes, many=True).data)

    @swagger_auto_schema(operation_summary='Activer ou désactiver un compte', request_body=openapi.Schema(type=openapi.TYPE_OBJECT, properties={}), tags=['utilisateurs'])
    @action(detail=True, methods=['post'], url_path='basculer-etat')
    def basculer_etat(self, request, pk=None):
        compte = self.get_object()
        if compte.pk == request.user.pk:
            raise ValidationError({'detail': 'Vous ne pouvez pas désactiver votre propre compte.'})
        compte.is_active = not compte.is_active
        compte.save(update_fields=['is_active'])
        etat = 'activé' if compte.is_active else 'désactivé'
        return Response({'detail': f'Compte de {compte.nom} {etat}.', 'utilisateur': UtilisateurSerializer(compte).data})

    @swagger_auto_schema(operation_summary='Remettre le mot de passe par défaut', request_body=openapi.Schema(type=openapi.TYPE_OBJECT, properties={}), tags=['utilisateurs'])
    @action(detail=True, methods=['post'], url_path='reinitialiser-mot-de-passe')
    def reinitialiser_mot_de_passe(self, request, pk=None):
        compte = self.get_object()
        compte.set_password(settings.MOT_DE_PASSE_PAR_DEFAUT)
        compte.save()
        return Response({'detail': f'Mot de passe de {compte.nom} réinitialisé : {settings.MOT_DE_PASSE_PAR_DEFAUT} (à changer à la première connexion).'})


class ClientViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = ClientSerializer

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update']:
            return [PeutCreer()]
        return [TousLesRoles()]

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('recherche', openapi.IN_QUERY, 'Nom, prénom, téléphone ou numéro de dossier', type=openapi.TYPE_STRING),
        openapi.Parameter('service', openapi.IN_QUERY, 'Clients ayant un dossier de ce service', type=openapi.TYPE_STRING),
        openapi.Parameter('statut', openapi.IN_QUERY, 'doit_payer ou solde', type=openapi.TYPE_STRING),
    ])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Client.objects.none()
        clients = Client.objects.all().prefetch_related('dossiers__paiements')
        params = self.request.query_params
        recherche = params.get('recherche', '').strip()
        if recherche:
            sans_espaces = recherche.replace(' ', '')
            filtre = Q(nom__icontains=recherche) | Q(prenom__icontains=recherche) | Q(telephone__icontains=recherche) | Q(dossiers__numero__icontains=recherche)
            ids = set(clients.filter(filtre).values_list('id', flat=True))
            ids |= {c.id for c in clients if sans_espaces in c.telephone.replace(' ', '')}
            clients = clients.filter(id__in=ids)
        if params.get('service'):
            clients = clients.filter(dossiers__service=params['service'])
        clients = clients.distinct()
        statut = params.get('statut')
        if statut == 'doit_payer':
            clients = clients.filter(id__in=[c.id for c in clients if services.reste_client(c) > 0])
        elif statut == 'solde':
            clients = clients.filter(id__in=[c.id for c in clients if c.dossiers.exists() and services.reste_client(c) == 0])
        return clients


class DossierViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    def get_serializer_class(self):
        if self.action == 'retrieve':
            return DossierDetailSerializer
        return DossierSerializer

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'changer_etape']:
            return [PeutCreer()]
        return [TousLesRoles()]

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('recherche', openapi.IN_QUERY, 'Numéro, pays, ville, nom ou téléphone du client', type=openapi.TYPE_STRING),
        openapi.Parameter('client', openapi.IN_QUERY, "Id d'un client", type=openapi.TYPE_INTEGER),
        openapi.Parameter('service', openapi.IN_QUERY, 'Visa, Billet, Hôtel ou Circuit', type=openapi.TYPE_STRING),
        openapi.Parameter('etape', openapi.IN_QUERY, 'Étape de 1 à 7', type=openapi.TYPE_INTEGER),
        openapi.Parameter('mes_dossiers', openapi.IN_QUERY, '1 = seulement les dossiers dont je suis responsable', type=openapi.TYPE_BOOLEAN),
    ])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Dossier.objects.none()
        dossiers = Dossier.objects.select_related('client', 'agent').prefetch_related('paiements')
        params = self.request.query_params
        if params.get('client'):
            dossiers = dossiers.filter(client_id=params['client'])
        if params.get('service'):
            dossiers = dossiers.filter(service=params['service'])
        if params.get('etape'):
            dossiers = dossiers.filter(etape=params['etape'])
        if oui(params.get('mes_dossiers', '')):
            dossiers = dossiers.filter(agent=self.request.user)
        recherche = params.get('recherche', '').strip()
        if recherche:
            dossiers = dossiers.filter(
                Q(numero__icontains=recherche) | Q(pays__icontains=recherche) | Q(ville__icontains=recherche)
                | Q(client__nom__icontains=recherche) | Q(client__prenom__icontains=recherche) | Q(client__telephone__icontains=recherche)
            )
        return dossiers.order_by('-numero')

    @swagger_auto_schema(
        operation_summary='Créer un dossier',
        operation_description="Le numéro est donné automatiquement. Les pièces à fournir et les échéances (départ, limite de paiement J-7, dépôt visa J-21) sont créées selon le service et le pays. Si un agent ne choisit pas d'agent responsable, c'est lui.",
        responses={201: DossierDetailSerializer},
    )
    def create(self, request, *args, **kwargs):
        donnees = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        if request.user.role == Role.AGENT and not donnees.get('agent'):
            donnees['agent'] = request.user.pk
        serializer = self.get_serializer(data=donnees)
        serializer.is_valid(raise_exception=True)
        dossier = services.creer_dossier(dict(serializer.validated_data), request.user)
        return Response(DossierDetailSerializer(dossier).data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        dossier = serializer.save()
        services.tracer(dossier, self.request.user, 'Dossier modifié')

    @swagger_auto_schema(operation_summary="Changer l'étape du dossier", request_body=ChangerEtapeSerializer, tags=['dossiers'])
    @action(detail=True, methods=['post'], url_path='changer-etape')
    def changer_etape(self, request, pk=None):
        dossier = self.get_object()
        donnees = ChangerEtapeSerializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        services.changer_etape(dossier, donnees.validated_data['etape'], request.user)
        return Response(DossierDetailSerializer(dossier).data)


class ReservationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = ReservationSerializer

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update']:
            return [PeutCreer()]
        return [TousLesRoles()]

    @swagger_auto_schema(manual_parameters=[openapi.Parameter('dossier', openapi.IN_QUERY, "Id d'un dossier", type=openapi.TYPE_INTEGER)])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Reservation.objects.none()
        reservations = Reservation.objects.select_related('dossier')
        if self.request.query_params.get('dossier'):
            reservations = reservations.filter(dossier_id=self.request.query_params['dossier'])
        return reservations

    def perform_create(self, serializer):
        serializer.instance = services.ajouter_reservation(dict(serializer.validated_data), self.request.user)

    def perform_update(self, serializer):
        reservation = serializer.save()
        services.tracer(reservation.dossier, self.request.user, f'Réservation modifiée · {reservation.fournisseur} · {reservation.etat}')


class PaiementViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    serializer_class = PaiementSerializer
    permission_classes = [TousLesRoles]

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('recherche', openapi.IN_QUERY, 'Numéro de reçu, numéro de dossier ou nom du client', type=openapi.TYPE_STRING),
        openapi.Parameter('dossier', openapi.IN_QUERY, "Id d'un dossier", type=openapi.TYPE_INTEGER),
        openapi.Parameter('moyen', openapi.IN_QUERY, 'Espèces, Wave / Mobile Money ou Virement', type=openapi.TYPE_STRING),
        openapi.Parameter('type', openapi.IN_QUERY, 'Acompte, Versement ou Solde', type=openapi.TYPE_STRING),
    ])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Paiement.objects.none()
        paiements = Paiement.objects.select_related('dossier__client', 'utilisateur')
        params = self.request.query_params
        if params.get('dossier'):
            paiements = paiements.filter(dossier_id=params['dossier'])
        if params.get('moyen'):
            paiements = paiements.filter(moyen=params['moyen'])
        if params.get('type'):
            paiements = paiements.filter(type=params['type'])
        recherche = params.get('recherche', '').strip()
        if recherche:
            paiements = paiements.filter(
                Q(numero_recu__icontains=recherche) | Q(dossier__numero__icontains=recherche)
                | Q(dossier__client__nom__icontains=recherche) | Q(dossier__client__prenom__icontains=recherche)
            )
        return paiements

    @swagger_auto_schema(
        operation_summary='Enregistrer un paiement',
        operation_description="Le paiement n'est jamais bloqué : un acompte inférieur à 50 % ou un montant supérieur au reste renvoie seulement des avertissements. Un agent ne peut enregistrer que des acomptes. Une décharge est créée pour un visa payé en espèces.",
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if request.user.role == Role.AGENT and serializer.validated_data['type'] != TypeVersement.ACOMPTE:
            raise PermissionDenied('Un agent ne peut enregistrer que des acomptes.')
        paiement, avertissements = services.enregistrer_paiement(dict(serializer.validated_data), request.user)
        donnees = PaiementSerializer(paiement).data
        donnees['avertissements'] = avertissements
        return Response(donnees, status=status.HTTP_201_CREATED)

    @swagger_auto_schema(operation_summary="Voir la décharge de visa d'un paiement", responses={200: DechargeSerializer, 404: 'Aucune décharge pour ce paiement'}, tags=['paiements'])
    @action(detail=True, methods=['get'])
    def decharge(self, request, pk=None):
        paiement = self.get_object()
        decharge = DechargeVisa.objects.filter(paiement=paiement).first()
        if not decharge:
            return Response({'detail': 'Aucune décharge pour ce paiement. Elle est créée seulement pour un versement en espèces sur un dossier de visa.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(DechargeSerializer(decharge).data)


class ModelePieceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ModelePiece.objects.all()
    serializer_class = ModelePieceSerializer
    permission_classes = [PeutCreer]

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('service', openapi.IN_QUERY, 'Visa, Billet, Hôtel ou Circuit', type=openapi.TYPE_STRING),
        openapi.Parameter('pays', openapi.IN_QUERY, 'Pays de destination (donne les pièces prévues pour un nouveau dossier)', type=openapi.TYPE_STRING),
    ])
    def list(self, request, *args, **kwargs):
        service = request.query_params.get('service')
        pays = request.query_params.get('pays')
        if service and pays:
            return Response(ModelePieceSerializer(services.modeles_pour(service, pays), many=True).data)
        return super().list(request, *args, **kwargs)


class PieceViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PieceSerializer
    permission_classes = [PeutCreer]

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('dossier', openapi.IN_QUERY, "Id d'un dossier", type=openapi.TYPE_INTEGER),
        openapi.Parameter('statut', openapi.IN_QUERY, 'reçue ou manquante', type=openapi.TYPE_STRING),
    ])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Piece.objects.none()
        pieces = Piece.objects.select_related('dossier', 'modele').order_by('dossier__date_voyage', 'id')
        params = self.request.query_params
        if params.get('dossier'):
            pieces = pieces.filter(dossier_id=params['dossier'])
        if params.get('statut'):
            pieces = pieces.filter(statut=params['statut'])
        return pieces

    @swagger_auto_schema(operation_summary='Cocher ou décocher une pièce (reçue / manquante)', request_body=openapi.Schema(type=openapi.TYPE_OBJECT, properties={}), tags=['pieces'])
    @action(detail=True, methods=['post'])
    def basculer(self, request, pk=None):
        piece = services.basculer_piece(self.get_object(), request.user)
        return Response(PieceSerializer(piece).data)


class EcheanceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    serializer_class = EcheanceSerializer
    permission_classes = [PeutCreer]

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('dossier', openapi.IN_QUERY, "Id d'un dossier", type=openapi.TYPE_INTEGER),
        openapi.Parameter('type', openapi.IN_QUERY, 'Limite de paiement, Dépôt visa, Départ ou Relance', type=openapi.TYPE_STRING),
        openapi.Parameter('voir_traitees', openapi.IN_QUERY, '1 = afficher aussi les échéances effectuées', type=openapi.TYPE_BOOLEAN),
        openapi.Parameter('alertes', openapi.IN_QUERY, '1 = seulement les échéances non faites dans 3 jours ou moins', type=openapi.TYPE_BOOLEAN),
    ])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Echeance.objects.none()
        echeances = Echeance.objects.select_related('dossier', 'responsable')
        params = self.request.query_params
        if params.get('dossier'):
            echeances = echeances.filter(dossier_id=params['dossier'])
        if params.get('type'):
            echeances = echeances.filter(type=params['type'])
        if self.action == 'list' and not oui(params.get('voir_traitees', '')):
            echeances = echeances.filter(traitee=False)
        if oui(params.get('alertes', '')):
            echeances = echeances.filter(traitee=False, date__lte=timezone.localdate() + timedelta(days=3))
        return echeances.order_by('date', 'id')

    @swagger_auto_schema(operation_summary='Ajouter une relance', operation_description='Crée une échéance de type Relance pour un dossier.')
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        donnees = serializer.validated_data
        relance = services.ajouter_relance(donnees['dossier'], donnees['date'], donnees['action'], donnees['responsable'], request.user)
        return Response(EcheanceSerializer(relance).data, status=status.HTTP_201_CREATED)

    @swagger_auto_schema(operation_summary='Marquer une échéance comme faite, ou la rouvrir', request_body=openapi.Schema(type=openapi.TYPE_OBJECT, properties={}), tags=['echeances'])
    @action(detail=True, methods=['post'])
    def basculer(self, request, pk=None):
        echeance = services.basculer_echeance(self.get_object(), request.user)
        return Response(EcheanceSerializer(echeance).data)


def resume_dossier(dossier):
    return {
        'id': dossier.id,
        'numero': dossier.numero,
        'libelle': f'{dossier.numero} – {dossier.service} {dossier.pays}',
        'client': services.nom_client(dossier.client),
        'date_voyage': dossier.date_voyage,
        'reste_a_payer': services.reste_a_payer(dossier),
    }


class TableauDeBordView(APIView):
    permission_classes = [TousLesRoles]

    @swagger_auto_schema(operation_summary='Tableau de bord selon le rôle connecté', tags=['tableau-de-bord'])
    def get(self, request):
        utilisateur = request.user
        aujourdhui = timezone.localdate()
        dossiers = list(Dossier.objects.select_related('client', 'agent').prefetch_related('paiements'))
        paiements_mois = Paiement.objects.filter(date__year=aujourdhui.year, date__month=aujourdhui.month)
        indicateurs = {
            'dossiers_du_mois': sum(1 for d in dossiers if d.date_creation.year == aujourdhui.year and d.date_creation.month == aujourdhui.month),
            'encaissements_du_mois': paiements_mois.aggregate(total=Sum('montant'))['total'] or Decimal(0),
            'restes_a_encaisser': sum((services.reste_a_payer(d) for d in dossiers), Decimal(0)),
            'departs_30_jours': sum(1 for d in dossiers if 0 <= (d.date_voyage - aujourdhui).days <= 30),
        }
        if utilisateur.role == Role.AGENT:
            indicateurs['mes_dossiers'] = sum(1 for d in dossiers if d.agent_id == utilisateur.id)
        doivent = sorted([d for d in dossiers if services.reste_a_payer(d) > 0], key=lambda d: d.date_voyage)[:5]
        proches = sorted([d for d in dossiers if 0 <= (d.date_voyage - aujourdhui).days <= 30], key=lambda d: d.date_voyage)[:5]
        reponse = {
            'role': utilisateur.role,
            'indicateurs': indicateurs,
            'qui_doit_payer': [resume_dossier(d) for d in doivent],
            'qui_voyage_bientot': [dict(resume_dossier(d), jours_restants=(d.date_voyage - aujourdhui).days) for d in proches],
        }
        if utilisateur.role != Role.COMPTABLE:
            manquantes = Piece.objects.select_related('dossier__client', 'modele').filter(statut=StatutPiece.MANQUANTE).order_by('dossier__date_voyage')[:5]
            reponse['papiers_manquants'] = PieceSerializer(manquantes, many=True).data
            relances = Echeance.objects.select_related('dossier', 'responsable').filter(type=TypeEcheance.RELANCE, traitee=False).order_by('date')[:5]
            reponse['relances'] = EcheanceSerializer(relances, many=True).data
            reponse['nombre_alertes'] = Echeance.objects.filter(traitee=False, date__lte=aujourdhui + timedelta(days=3)).count()
        else:
            recents = Paiement.objects.select_related('dossier__client', 'utilisateur')[:6]
            reponse['paiements_recents'] = PaiementSerializer(recents, many=True).data
        if utilisateur.role == Role.DIRECTRICE:
            total = len(dossiers) or 1
            reponse['repartition_etapes'] = [
                {'etape': i + 1, 'libelle': libelle, 'nombre': sum(1 for d in dossiers if d.etape == i + 1),
                 'part': round(sum(1 for d in dossiers if d.etape == i + 1) / total * 100)}
                for i, libelle in enumerate(ETAPES)
            ]
        return Response(reponse)


class StatistiquesView(APIView):
    permission_classes = [EstDirectrice]

    @swagger_auto_schema(
        operation_summary='Statistiques (directrice seulement)',
        manual_parameters=[openapi.Parameter('periode', openapi.IN_QUERY, 'Mois au format AAAA-MM. Vide = toute la période.', type=openapi.TYPE_STRING)],
        tags=['statistiques'],
    )
    def get(self, request):
        periode = request.query_params.get('periode', '').strip()
        dossiers = Dossier.objects.select_related('client').prefetch_related('paiements')
        paiements = Paiement.objects.select_related('dossier')
        if periode:
            try:
                annee, mois = [int(x) for x in periode.split('-')]
            except ValueError:
                raise ValidationError({'periode': 'Format attendu : AAAA-MM (exemple 2026-11).'})
            dossiers_periode = dossiers.filter(date_creation__year=annee, date_creation__month=mois)
            paiements_periode = paiements.filter(date__year=annee, date__month=mois)
        else:
            dossiers_periode = dossiers
            paiements_periode = paiements
        destinations = {}
        for d in dossiers_periode:
            cle = f'{d.pays} · {d.ville}'
            destinations[cle] = destinations.get(cle, 0) + 1
        aujourdhui = timezone.localdate()
        par_mois = []
        for decalage in range(5, -1, -1):
            mois_index = aujourdhui.month - 1 - decalage
            annee_m = aujourdhui.year + mois_index // 12
            mois_m = mois_index % 12 + 1
            total_m = paiements.filter(date__year=annee_m, date__month=mois_m).aggregate(total=Sum('montant'))['total'] or Decimal(0)
            par_mois.append({'mois': f'{annee_m}-{mois_m:02d}', 'libelle': f'{MOIS[mois_m - 1]} {annee_m}', 'montant': total_m})
        return Response({
            'periode': periode or 'toute la période',
            'nombre_dossiers': dossiers_periode.count(),
            'encaisse': paiements_periode.aggregate(total=Sum('montant'))['total'] or Decimal(0),
            'restes_a_encaisser': sum((services.reste_a_payer(d) for d in dossiers), Decimal(0)),
            'chiffre_affaires': dossiers_periode.aggregate(total=Sum('montant_total'))['total'] or Decimal(0),
            'dossiers_par_service': [{'service': s.value, 'nombre': dossiers_periode.filter(service=s.value).count()} for s in Service],
            'dossiers_par_destination': [{'destination': k, 'nombre': v} for k, v in sorted(destinations.items(), key=lambda x: -x[1])],
            'encaissements_par_service': [
                {'service': s.value, 'montant': paiements_periode.filter(dossier__service=s.value).aggregate(total=Sum('montant'))['total'] or Decimal(0)}
                for s in Service
            ],
            'paiements_par_mois': par_mois,
        })
