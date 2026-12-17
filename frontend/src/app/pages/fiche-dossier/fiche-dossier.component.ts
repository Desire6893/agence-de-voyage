import { Component, Input, OnChanges, SimpleChanges } from '@angular/core';
import { RouterLink } from '@angular/router';
import { DonneesService } from '../../core/donnees.service';
import { SessionService } from '../../core/session.service';
import { Client, Dossier, ETAPES } from '../../core/models';
import { dateFr, fcfa, heureFr, joursRestants, messageErreur } from '../../core/outils';

@Component({
  selector: 'app-fiche-dossier',
  imports: [RouterLink],
  templateUrl: './fiche-dossier.component.html',
  styleUrl: './fiche-dossier.component.css'
})
export class FicheDossierComponent implements OnChanges {
  @Input() id = '';
  @Input() message = '';
  etapes = ETAPES;
  fcfa = fcfa;
  dateFr = dateFr;
  heureFr = heureFr;
  joursRestants = joursRestants;
  erreur = '';

  constructor(public donnees: DonneesService, public session: SessionService) {}

  ngOnChanges(changements: SimpleChanges): void {
    if (changements['id']) {
      this.erreur = '';
      this.donnees.chargerDossier(Number(this.id)).catch((e) => (this.erreur = messageErreur(e)));
    }
  }

  private async executer(action: () => Promise<void>): Promise<void> {
    this.erreur = '';
    try {
      await action();
    } catch (e) {
      this.erreur = messageErreur(e);
    }
  }

  get dossier(): Dossier | undefined {
    return this.donnees.dossier(Number(this.id));
  }

  get client(): Client | undefined {
    const x = this.dossier;
    return x ? this.donnees.client(x.clientId) : undefined;
  }

  get pourcentagePaye(): number {
    const x = this.dossier;
    if (!x || !x.montantTotal) {
      return 0;
    }
    return Math.min(100, Math.round((this.donnees.totalPaye(x.id) / x.montantTotal) * 100));
  }

  get piecesRecues(): number {
    const x = this.dossier;
    return x ? this.donnees.piecesDu(x.id).filter((p) => p.statut === 'reçue').length : 0;
  }

  changerEtape(etape: number): void {
    const x = this.dossier;
    if (x && this.session.peutCreer) {
      this.executer(() => this.donnees.changerEtape(x.id, etape));
    }
  }

  basculerPiece(id: number): void {
    if (this.session.peutGererPieces) {
      this.executer(() => this.donnees.basculerPiece(id));
    }
  }

  basculerEcheance(id: number): void {
    if (this.session.peutGererPieces) {
      this.executer(() => this.donnees.basculerEcheance(id));
    }
  }

  aDecharge(paiementId: number): boolean {
    return this.donnees.aUneDecharge(paiementId);
  }
}
