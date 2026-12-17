import { Component, Input, OnChanges } from '@angular/core';
import { RouterLink } from '@angular/router';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';
import { DonneesService } from '../../core/donnees.service';
import { DechargeVisa, Dossier, Paiement } from '../../core/models';
import { dateFr, fcfa, messageErreur, montantEnLettres } from '../../core/outils';
import { VAGUES } from '../recu/vagues';

@Component({
  selector: 'app-decharge',
  imports: [RouterLink],
  templateUrl: './decharge.component.html'
})
export class DechargeComponent implements OnChanges {
  @Input() id = '';
  copies = [1, 2];
  fcfa = fcfa;
  dateFr = dateFr;
  montantEnLettres = montantEnLettres;
  vagues: SafeHtml;
  erreur = '';
  charge = false;

  constructor(public donnees: DonneesService, sanitizer: DomSanitizer) {
    this.vagues = sanitizer.bypassSecurityTrustHtml(VAGUES);
  }

  ngOnChanges(): void {
    this.erreur = '';
    this.charge = false;
    this.donnees
      .chargerDecharge(Number(this.id))
      .catch((e) => (this.erreur = messageErreur(e)))
      .finally(() => (this.charge = true));
  }

  get paiement(): Paiement | undefined {
    return this.donnees.paiement(Number(this.id));
  }

  get decharge(): DechargeVisa | undefined {
    const p = this.paiement;
    return p ? this.donnees.dechargeDu(p.id) : undefined;
  }

  get dossier(): Dossier | undefined {
    const p = this.paiement;
    return p ? this.donnees.dossier(p.dossierId) : undefined;
  }

  get resteApres(): number {
    const p = this.paiement;
    return p ? this.donnees.resteApres(p.id) : 0;
  }

  imprimer(): void {
    window.print();
  }
}
