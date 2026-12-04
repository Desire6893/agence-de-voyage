from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import DechargeVisa, Dossier, Echeance, Historique, Paiement, Piece, RappelEnvoye, Utilisateur


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', EMAIL_AGENCE='')
class ApiTests(APITestCase):
    def setUp(self):
        call_command('charger_donnees_demo', stdout=StringIO())

    def connecter(self, identifiant):
        reponse = self.client.post('/api/auth/connexion/', {'identifiant': identifiant, 'mot_de_passe': 'adjoba2026'}, format='json')
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {reponse.data['acces']}")
        return reponse

    def test_connexion_mauvais_mot_de_passe(self):
        reponse = self.client.post('/api/auth/connexion/', {'identifiant': 'directrice', 'mot_de_passe': 'faux'}, format='json')
        self.assertEqual(reponse.status_code, 401)
        self.assertEqual(reponse.data['detail'], 'Identifiant ou mot de passe incorrect.')

    def test_connexion_compte_desactive(self):
        reponse = self.client.post('/api/auth/connexion/', {'identifiant': 'agent.2', 'mot_de_passe': 'adjoba2026'}, format='json')
        self.assertEqual(reponse.status_code, 403)
        self.assertIn('désactivé', reponse.data['detail'])

    def test_sans_connexion_refuse(self):
        self.assertEqual(self.client.get('/api/clients/').status_code, 401)

    def test_comptable_ne_cree_pas_de_client(self):
        self.connecter('comptable')
        reponse = self.client.post('/api/clients/', {'nom': 'Test', 'telephone': '0700000099', 'numero_piece': 'X1'}, format='json')
        self.assertEqual(reponse.status_code, 403)

    def test_comptable_sans_acces_pieces(self):
        self.connecter('comptable')
        self.assertEqual(self.client.get('/api/pieces/').status_code, 403)
        self.assertEqual(self.client.get('/api/echeances/').status_code, 403)

    def test_agent_sans_statistiques_ni_utilisateurs(self):
        self.connecter('agent.1')
        self.assertEqual(self.client.get('/api/statistiques/').status_code, 403)
        self.assertEqual(self.client.get('/api/utilisateurs/').status_code, 403)

    def test_creation_dossier_avec_pieces_et_echeances(self):
        self.connecter('agent.1')
        client = self.client.post('/api/clients/', {'civilite': 'Mme', 'nom': 'Nouvelle', 'prenom': 'Cliente', 'telephone': '07 11 22 33 44', 'numero_piece': 'P-1'}, format='json')
        self.assertEqual(client.status_code, 201, client.data)
        depart = (timezone.localdate() + timedelta(days=40)).isoformat()
        reponse = self.client.post('/api/dossiers/', {'client': client.data['id'], 'service': 'Visa', 'pays': 'Canada', 'ville': 'Québec', 'date_voyage': depart, 'montant_total': 600000}, format='json')
        self.assertEqual(reponse.status_code, 201, reponse.data)
        self.assertEqual(reponse.data['numero'], '0004')
        self.assertEqual(reponse.data['etape'], 2)
        self.assertEqual(len(reponse.data['pieces']), 4)
        self.assertEqual(Echeance.objects.filter(dossier_id=reponse.data['id']).count(), 3)
        self.assertEqual(reponse.data['agent'], Utilisateur.objects.get(username='agent.1').id)

    def test_agent_seulement_acomptes(self):
        self.connecter('agent.1')
        dossier = Dossier.objects.get(numero='0001')
        reponse = self.client.post('/api/paiements/', {'dossier': dossier.id, 'montant': 100000, 'moyen': 'Virement', 'type': 'Solde'}, format='json')
        self.assertEqual(reponse.status_code, 403)

    def test_paiement_avertit_sans_bloquer_et_decharge(self):
        self.connecter('comptable')
        dossier = Dossier.objects.get(numero='0001')
        reponse = self.client.post('/api/paiements/', {'dossier': dossier.id, 'montant': 600000, 'moyen': 'Espèces', 'type': 'Versement'}, format='json')
        self.assertEqual(reponse.status_code, 201, reponse.data)
        self.assertEqual(reponse.data['numero_recu'], 'R-000125')
        self.assertTrue(any('dépasse' in a for a in reponse.data['avertissements']))
        self.assertTrue(DechargeVisa.objects.filter(paiement_id=reponse.data['id']).exists())
        detail = self.client.get(f'/api/dossiers/{dossier.id}/')
        self.assertEqual(detail.data['reste_a_payer'], 0)
        self.assertEqual(detail.data['trop_percu'], 100000)

    def test_acompte_faible_avertit(self):
        self.connecter('agent.1')
        dossier = Dossier.objects.get(numero='0002')
        Paiement.objects.filter(dossier=dossier).delete()
        reponse = self.client.post('/api/paiements/', {'dossier': dossier.id, 'montant': 100000, 'moyen': 'Virement', 'type': 'Acompte'}, format='json')
        self.assertEqual(reponse.status_code, 201)
        self.assertTrue(any('50 %' in a for a in reponse.data['avertissements']))
        self.assertFalse(DechargeVisa.objects.filter(paiement_id=reponse.data['id']).exists())

    def test_basculer_piece(self):
        self.connecter('agent.1')
        piece = Piece.objects.filter(statut='manquante').first()
        reponse = self.client.post(f'/api/pieces/{piece.id}/basculer/')
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data['statut'], 'reçue')

    def test_directrice_ne_se_desactive_pas(self):
        reponse = self.connecter('directrice')
        moi = reponse.data['utilisateur']['id']
        self.assertEqual(self.client.post(f'/api/utilisateurs/{moi}/basculer-etat/').status_code, 400)

    def test_tableau_de_bord_selon_role(self):
        self.connecter('comptable')
        reponse = self.client.get('/api/tableau-de-bord/')
        self.assertEqual(reponse.status_code, 200)
        self.assertIn('paiements_recents', reponse.data)
        self.assertNotIn('papiers_manquants', reponse.data)

    def test_statistiques_directrice(self):
        self.connecter('directrice')
        reponse = self.client.get('/api/statistiques/', {'periode': ''})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data['nombre_dossiers'], 3)

    def test_rappels_automatiques(self):
        dossier = Dossier.objects.get(numero='0002')
        jour = dossier.date_voyage - timedelta(days=1)
        call_command('envoyer_rappels', date=jour.isoformat(), stdout=StringIO())
        adresses = {m.to[0] for m in mail.outbox}
        self.assertIn('client.exemple2@exemple.ci', adresses)
        self.assertIn('agent.1@adjoba-travel.ci', adresses)
        self.assertIn('directrice@adjoba-travel.ci', adresses)
        nombre = len(mail.outbox)
        call_command('envoyer_rappels', date=jour.isoformat(), stdout=StringIO())
        self.assertEqual(len(mail.outbox), nombre)
        self.assertTrue(RappelEnvoye.objects.filter(dossier=dossier, palier=1).exists())
        self.assertTrue(Historique.objects.filter(dossier=dossier, utilisateur__isnull=True).exists())

    def test_documentation_api(self):
        self.assertEqual(self.client.get('/api/docs.json').status_code, 200)
