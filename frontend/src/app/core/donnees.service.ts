import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, firstValueFrom, of } from 'rxjs';
import { API_URL } from './config';
import {
  Client, DechargeVisa, Donnees, Dossier, Echeance, Historique, ModelePiece, MoyenPaiement, Paiement, Piece,
  Reservation, Role, Service, TypeVersement, Utilisateur
} from './models';
import { ApiUtilisateur, SessionService, versUtilisateur } from './session.service';
import { messageErreur } from './outils';

type Api = Record<string, any>;

export interface Statistiques {
  nombreDossiers: number;
  encaisse: number;
  restesAEncaisser: number;
  chiffreAffaires: number;
  dossiersParService: { service: string; nombre: number }[];
  dossiersParDestination: { destination: string; nombre: number }[];
  encaissementsParService: { service: string; montant: number }[];
  paiementsParMois: { mois: string; montant: number }[];
}

function vide(): Donnees {
  return {
    utilisateurs: [],
    clients: [],
    dossiers: [],
    reservations: [],
    paiements: [],
    decharges: [],
    modelesPieces: [],
    pieces: [],
    echeances: [],
    historiques: []
  };
}

function versClient(c: Api): Client {
  return {
    id: c['id'],
    civilite: c['civilite'],
    nom: c['nom'],
    prenom: c['prenom'] ?? '',
    telephone: c['telephone'],
    email: c['email'] ?? '',
    typePiece: c['type_piece'],
    numeroPiece: c['numero_piece']
  };
}

function versDossier(x: Api): Dossier {
  return {
    id: x['id'],
    numero: x['numero'],
    clientId: x['client'],
    service: x['service'],
    pays: x['pays'],
    ville: x['ville'],
    dateVoyage: x['date_voyage'],
    montantTotal: Number(x['montant_total']),
    agentId: x['agent'],
    etape: x['etape'],
    dateCreation: x['date_creation']
  };
}

function versReservation(r: Api): Reservation {
  return {
    id: r['id'],
    dossierId: r['dossier'],
    type: r['type'],
    fournisseur: r['fournisseur'],
    dateDebut: r['date_debut'],
    dateFin: r['date_fin'] ?? '',
    montant: Number(r['montant']),
    etat: r['etat']
  };
}

function versPaiement(p: Api): Paiement {
  return {
    id: p['id'],
    dossierId: p['dossier'],
    montant: Number(p['montant']),
    date: p['date'],
    moyen: p['moyen'],
    type: p['type'],
    numeroRecu: p['numero_recu'],
    utilisateurId: p['utilisateur'],
    dateHeureSaisie: p['date_heure_saisie']
  };
}

function versDecharge(dc: Api): DechargeVisa {
  return {
    id: dc['id'],
    paiementId: dc['paiement'],
    lieu: dc['lieu'],
    dateSignature: dc['date_signature'],
    montantVerse: Number(dc['montant_verse']),
    nomPayeur: dc['nom_payeur'],
    pieceIdentite: dc['piece_identite'],
    nomCandidat: dc['nom_candidat'],
    destinationVisa: dc['destination_visa'],
    nombreExemplaires: dc['nombre_exemplaires']
  };
}

function versModele(m: Api): ModelePiece {
  return { id: m['id'], nomPiece: m['nom'], service: m['service'], pays: m['pays'] };
}

function versPiece(p: Api): Piece {
  return {
    id: p['id'],
    dossierId: p['dossier'],
    modeleId: p['modele'],
    nom: p['nom'],
    statut: p['statut'],
    dateReception: p['date_reception'] ?? null
  };
}

function versEcheance(e: Api): Echeance {
  return {
    id: e['id'],
    dossierId: e['dossier'],
    type: e['type'],
    date: e['date'],
    action: e['action'],
    responsableId: e['responsable'],
    traitee: e['traitee']
  };
}

function versHistorique(h: Api): Historique {
  return {
    id: h['id'],
    dossierId: h['dossier'],
    utilisateurId: h['utilisateur'] ?? 0,
    action: h['action'],
    dateHeure: h['date_heure']
  };
}

@Injectable({ providedIn: 'root' })
export class DonneesService {
  d: Donnees = vide();
  erreur = '';
  private noms = new Map<number, string>();
  private resteDossier = new Map<number, number>();
  private payeDossier = new Map<number, number>();
  private tropDossier = new Map<number, number>();
  private resteDuClient = new Map<number, number>();
  private resteApresPaiement = new Map<number, number>();
  private avecDecharge = new Set<number>();
  private chargePour: string | null = null;
  private enCours: Promise<void> | null = null;

  constructor(private http: HttpClient, private session: SessionService) {}

  private lireListe(chemin: string): Observable<Api[]> {
    return this.http.get<Api[]>(`${API_URL}/${chemin}`);
  }

  pret(): Promise<void> {
    const jeton = this.session.jeton;
    if (jeton && this.chargePour === jeton) {
      return Promise.resolve();
    }
    return this.charger();
  }

  charger(): Promise<void> {
    const precedent = this.enCours ?? Promise.resolve();
    const courant: Promise<void> = precedent
      .catch(() => undefined)
      .then(() => this.toutCharger())
      .finally(() => {
        if (this.enCours === courant) {
          this.enCours = null;
        }
      });
    this.enCours = courant;
    return courant;
  }

  private async toutCharger(): Promise<void> {
    const jeton = this.session.jeton;
    const role = this.session.role;
    if (!jeton || !role) {
      this.vider();
      return;
    }
    const gestion = role !== 'comptable';
    try {
      const [moi, utilisateurs, clients, dossiers, reservations, paiements, pieces, echeances, modeles] = await Promise.all([
        firstValueFrom(this.http.get<Api>(`${API_URL}/auth/moi/`)),
        firstValueFrom(this.lireListe(role === 'directrice' ? 'utilisateurs/' : 'utilisateurs/agents/')),
        firstValueFrom(this.lireListe('clients/')),
        firstValueFrom(this.lireListe('dossiers/')),
        firstValueFrom(this.lireListe('reservations/')),
        firstValueFrom(this.lireListe('paiements/')),
        firstValueFrom(gestion ? this.lireListe('pieces/') : of([])),
        firstValueFrom(gestion ? this.lireListe('echeances/?voir_traitees=1') : of([])),
        firstValueFrom(gestion ? this.lireListe('modeles-pieces/') : of([]))
      ]);
      if (this.session.jeton !== jeton) {
        return;
      }
      this.session.mettreAJour(moi as ApiUtilisateur);
      const noms = new Map<number, string>();
      const utilisateursListe = utilisateurs.map((u) => versUtilisateur(u as ApiUtilisateur));
      const moiConverti = versUtilisateur(moi as ApiUtilisateur);
      if (!utilisateursListe.some((u) => u.id === moiConverti.id)) {
        utilisateursListe.push(moiConverti);
      }
      for (const u of utilisateursListe) {
        noms.set(u.id, u.nom);
      }
      this.resteDossier.clear();
      this.payeDossier.clear();
      this.tropDossier.clear();
      for (const x of dossiers) {
        noms.set(x['agent'], x['agent_nom']);
        this.retenirDossier(x);
      }
      this.resteDuClient.clear();
      for (const c of clients) {
        this.resteDuClient.set(c['id'], Number(c['reste_a_payer']));
      }
      this.resteApresPaiement.clear();
      this.avecDecharge.clear();
      for (const p of paiements) {
        noms.set(p['utilisateur'], p['utilisateur_nom']);
        this.retenirPaiement(p);
      }
      for (const e of echeances) {
        noms.set(e['responsable'], e['responsable_nom']);
      }
      for (const [id, nom] of this.noms) {
        if (!noms.has(id)) {
          noms.set(id, nom);
        }
      }
      this.noms = noms;
      this.d = {
        utilisateurs: utilisateursListe,
        clients: clients.map(versClient),
        dossiers: dossiers.map(versDossier),
        reservations: reservations.map(versReservation),
        paiements: paiements.map(versPaiement),
        decharges: this.d.decharges.filter((dc) => this.avecDecharge.has(dc.paiementId)),
        modelesPieces: modeles.map(versModele),
        pieces: pieces.map(versPiece),
        echeances: echeances.map(versEcheance),
        historiques: this.d.historiques
      };
      this.chargePour = jeton;
      this.erreur = '';
    } catch (e) {
      this.erreur = messageErreur(e);
      throw e;
    }
  }

  private vider(): void {
    this.d = vide();
    this.noms.clear();
    this.resteDossier.clear();
    this.payeDossier.clear();
    this.tropDossier.clear();
    this.resteDuClient.clear();
    this.resteApresPaiement.clear();
    this.avecDecharge.clear();
    this.chargePour = null;
  }

  private retenirDossier(x: Api): void {
    this.resteDossier.set(x['id'], Number(x['reste_a_payer']));
    this.payeDossier.set(x['id'], Number(x['total_paye']));
    this.tropDossier.set(x['id'], Number(x['trop_percu']));
  }

  private retenirPaiement(p: Api): void {
    this.resteApresPaiement.set(p['id'], Number(p['reste_apres']));
    if (p['a_decharge']) {
      this.avecDecharge.add(p['id']);
    }
  }

  async chargerDossier(id: number): Promise<void> {
    if (!id) {
      return;
    }
    const x = await firstValueFrom(this.http.get<Api>(`${API_URL}/dossiers/${id}/`));
    this.retenirDossier(x);
    const dossier = versDossier(x);
    this.d.dossiers = [...this.d.dossiers.filter((y) => y.id !== id), dossier];
    for (const h of x['historique'] ?? []) {
      this.noms.set(h['utilisateur'] ?? 0, h['utilisateur_nom']);
    }
    this.d.historiques = [
      ...this.d.historiques.filter((h) => h.dossierId !== id),
      ...(x['historique'] ?? []).map(versHistorique)
    ];
  }

  async chargerDecharge(paiementId: number): Promise<void> {
    if (!paiementId || !this.avecDecharge.has(paiementId)) {
      return;
    }
    const dc = await firstValueFrom(this.http.get<Api>(`${API_URL}/paiements/${paiementId}/decharge/`));
    this.d.decharges = [...this.d.decharges.filter((x) => x.paiementId !== paiementId), versDecharge(dc)];
  }

  async statistiques(periode: string): Promise<Statistiques> {
    const s = await firstValueFrom(
      this.http.get<Api>(`${API_URL}/statistiques/`, { params: periode ? { periode } : {} })
    );
    return {
      nombreDossiers: s['nombre_dossiers'],
      encaisse: Number(s['encaisse']),
      restesAEncaisser: Number(s['restes_a_encaisser']),
      chiffreAffaires: Number(s['chiffre_affaires']),
      dossiersParService: s['dossiers_par_service'],
      dossiersParDestination: s['dossiers_par_destination'],
      encaissementsParService: (s['encaissements_par_service'] as Api[]).map((e) => ({ service: e['service'], montant: Number(e['montant']) })),
      paiementsParMois: (s['paiements_par_mois'] as Api[]).map((p) => ({ mois: p['mois'], montant: Number(p['montant']) }))
    };
  }

  private async apresModification(dossierId?: number): Promise<void> {
    await this.charger();
    if (dossierId) {
      await this.chargerDossier(dossierId);
    }
  }

  utilisateur(id: number): Utilisateur | undefined {
    return this.d.utilisateurs.find((u) => u.id === id);
  }

  nomUtilisateur(id: number): string {
    return this.utilisateur(id)?.nom ?? this.noms.get(id) ?? '—';
  }

  client(id: number): Client | undefined {
    return this.d.clients.find((c) => c.id === id);
  }

  nomClient(id: number): string {
    const c = this.client(id);
    return c ? `${c.nom} ${c.prenom}`.trim() : '—';
  }

  dossier(id: number): Dossier | undefined {
    return this.d.dossiers.find((x) => x.id === id);
  }

  libelleDossier(x: Dossier): string {
    return `${x.numero} – ${x.service} ${x.pays}`;
  }

  dossiersDuClient(clientId: number): Dossier[] {
    return this.d.dossiers.filter((x) => x.clientId === clientId);
  }

  agents(): Utilisateur[] {
    return this.d.utilisateurs.filter((u) => u.role === 'agent' && u.etat === 'actif');
  }

  paiementsDu(dossierId: number): Paiement[] {
    return this.d.paiements
      .filter((p) => p.dossierId === dossierId)
      .sort((a, b) => b.dateHeureSaisie.localeCompare(a.dateHeureSaisie));
  }

  paiement(id: number): Paiement | undefined {
    return this.d.paiements.find((p) => p.id === id);
  }

  aUneDecharge(paiementId: number): boolean {
    return this.avecDecharge.has(paiementId);
  }

  dechargeDu(paiementId: number): DechargeVisa | undefined {
    return this.d.decharges.find((x) => x.paiementId === paiementId);
  }

  resteApres(paiementId: number): number {
    return this.resteApresPaiement.get(paiementId) ?? 0;
  }

  reservationsDu(dossierId: number): Reservation[] {
    return this.d.reservations.filter((r) => r.dossierId === dossierId);
  }

  piecesDu(dossierId: number): Piece[] {
    return this.d.pieces.filter((p) => p.dossierId === dossierId);
  }

  echeancesDu(dossierId: number): Echeance[] {
    return this.d.echeances
      .filter((e) => e.dossierId === dossierId)
      .sort((a, b) => a.date.localeCompare(b.date));
  }

  historiqueDu(dossierId: number) {
    return this.d.historiques
      .filter((h) => h.dossierId === dossierId)
      .sort((a, b) => b.dateHeure.localeCompare(a.dateHeure) || b.id - a.id);
  }

  totalPaye(dossierId: number): number {
    return this.payeDossier.get(dossierId) ?? 0;
  }

  resteAPayer(dossierId: number): number {
    return this.resteDossier.get(dossierId) ?? 0;
  }

  tropPercu(dossierId: number): number {
    return this.tropDossier.get(dossierId) ?? 0;
  }

  resteClient(clientId: number): number {
    return this.resteDuClient.get(clientId) ?? 0;
  }

  piecesManquantes(dossierId: number): Piece[] {
    return this.piecesDu(dossierId).filter((p) => p.statut === 'manquante');
  }

  modelesPour(service: Service, pays: string) {
    const exacts = this.d.modelesPieces.filter((m) => m.service === service && m.pays === pays);
    return exacts.length ? exacts : this.d.modelesPieces.filter((m) => m.service === service && m.pays === '*');
  }

  async ajouterClient(donnees: Omit<Client, 'id'>): Promise<Client> {
    const c = await firstValueFrom(
      this.http.post<Api>(`${API_URL}/clients/`, {
        civilite: donnees.civilite,
        nom: donnees.nom,
        prenom: donnees.prenom,
        telephone: donnees.telephone,
        email: donnees.email,
        type_piece: donnees.typePiece,
        numero_piece: donnees.numeroPiece
      })
    );
    await this.apresModification();
    return versClient(c);
  }

  async ajouterDossier(
    donnees: Pick<Dossier, 'clientId' | 'service' | 'pays' | 'ville' | 'dateVoyage' | 'montantTotal' | 'agentId'>
  ): Promise<Dossier> {
    const x = await firstValueFrom(
      this.http.post<Api>(`${API_URL}/dossiers/`, {
        client: donnees.clientId,
        service: donnees.service,
        pays: donnees.pays,
        ville: donnees.ville,
        date_voyage: donnees.dateVoyage,
        montant_total: donnees.montantTotal,
        agent: donnees.agentId || null
      })
    );
    await this.apresModification(x['id']);
    return versDossier(x);
  }

  async ajouterReservation(donnees: Omit<Reservation, 'id'>): Promise<Reservation> {
    const r = await firstValueFrom(
      this.http.post<Api>(`${API_URL}/reservations/`, {
        dossier: donnees.dossierId,
        type: donnees.type,
        fournisseur: donnees.fournisseur,
        date_debut: donnees.dateDebut,
        date_fin: donnees.dateFin || null,
        montant: donnees.montant,
        etat: donnees.etat
      })
    );
    await this.apresModification(donnees.dossierId);
    return versReservation(r);
  }

  async enregistrerPaiement(donnees: {
    dossierId: number;
    montant: number;
    date: string;
    moyen: MoyenPaiement;
    type: TypeVersement;
  }): Promise<{ paiement: Paiement; avertissements: string[] }> {
    const p = await firstValueFrom(
      this.http.post<Api>(`${API_URL}/paiements/`, {
        dossier: donnees.dossierId,
        montant: donnees.montant,
        date: donnees.date,
        moyen: donnees.moyen,
        type: donnees.type
      })
    );
    await this.apresModification(donnees.dossierId);
    return { paiement: versPaiement(p), avertissements: p['avertissements'] ?? [] };
  }

  async changerEtape(dossierId: number, etape: number): Promise<void> {
    await firstValueFrom(this.http.post<Api>(`${API_URL}/dossiers/${dossierId}/changer-etape/`, { etape }));
    await this.apresModification(dossierId);
  }

  async basculerPiece(pieceId: number): Promise<void> {
    const p = await firstValueFrom(this.http.post<Api>(`${API_URL}/pieces/${pieceId}/basculer/`, {}));
    await this.apresModification(p['dossier']);
  }

  async basculerEcheance(echeanceId: number): Promise<void> {
    const e = await firstValueFrom(this.http.post<Api>(`${API_URL}/echeances/${echeanceId}/basculer/`, {}));
    await this.apresModification(e['dossier']);
  }

  async ajouterRelance(dossierId: number, date: string, action: string, responsableId: number): Promise<void> {
    await firstValueFrom(
      this.http.post<Api>(`${API_URL}/echeances/`, { dossier: dossierId, date, action, responsable: responsableId })
    );
    await this.apresModification(dossierId);
  }

  async ajouterUtilisateur(donnees: { nom: string; identifiant: string; motDePasse: string; role: Role }): Promise<Utilisateur> {
    const u = await firstValueFrom(
      this.http.post<Api>(`${API_URL}/utilisateurs/`, {
        nom: donnees.nom,
        identifiant: donnees.identifiant,
        mot_de_passe: donnees.motDePasse,
        role: donnees.role
      })
    );
    await this.apresModification();
    return versUtilisateur(u as ApiUtilisateur);
  }

  async basculerEtatUtilisateur(id: number): Promise<string> {
    const r = await firstValueFrom(this.http.post<Api>(`${API_URL}/utilisateurs/${id}/basculer-etat/`, {}));
    await this.apresModification();
    return r['detail'];
  }

  async reinitialiserMotDePasse(id: number): Promise<string> {
    const r = await firstValueFrom(this.http.post<Api>(`${API_URL}/utilisateurs/${id}/reinitialiser-mot-de-passe/`, {}));
    return r['detail'];
  }

  async changerMotDePasse(actuel: string, nouveau: string, confirmation: string): Promise<string> {
    const r = await firstValueFrom(
      this.http.post<Api>(`${API_URL}/auth/mot-de-passe/`, { actuel, nouveau, confirmation })
    );
    return r['detail'];
  }
}
