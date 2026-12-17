import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DonneesService, Statistiques } from '../../core/donnees.service';
import { aujourdhui, fcfa, messageErreur } from '../../core/outils';

interface Barre {
  libelle: string;
  valeur: number;
  texte: string;
  part: number;
}

const MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];

@Component({
  selector: 'app-statistiques',
  imports: [FormsModule],
  templateUrl: './statistiques.component.html',
  styleUrl: './statistiques.component.css'
})
export class StatistiquesComponent implements OnInit {
  private periodeChoisie = aujourdhui().substring(0, 7);
  private stats: Statistiques | null = null;
  private demande = 0;
  fcfa = fcfa;
  erreur = '';

  constructor(private donnees: DonneesService) {}

  ngOnInit(): void {
    this.charger();
  }

  get periode(): string {
    return this.periodeChoisie;
  }

  set periode(valeur: string) {
    this.periodeChoisie = valeur;
    this.charger();
  }

  private async charger(): Promise<void> {
    const numero = ++this.demande;
    this.erreur = '';
    try {
      const stats = await this.donnees.statistiques(this.periodeChoisie);
      if (numero === this.demande) {
        this.stats = stats;
      }
    } catch (e) {
      if (numero === this.demande) {
        this.erreur = messageErreur(e);
      }
    }
  }

  get periodes(): { valeur: string; libelle: string }[] {
    const liste: { valeur: string; libelle: string }[] = [{ valeur: '', libelle: 'Toute la période' }];
    const d = new Date();
    for (let i = 0; i < 12; i++) {
      const m = new Date(d.getFullYear(), d.getMonth() - i, 1);
      const valeur = `${m.getFullYear()}-${String(m.getMonth() + 1).padStart(2, '0')}`;
      liste.push({ valeur, libelle: `${MOIS[m.getMonth()]} ${m.getFullYear()}` });
    }
    return liste;
  }

  private barres(valeurs: { libelle: string; valeur: number }[], argent: boolean): Barre[] {
    const max = Math.max(1, ...valeurs.map((v) => v.valeur));
    return valeurs.map((v) => ({
      ...v,
      texte: argent ? fcfa(v.valeur) : `${v.valeur} dossier${v.valeur > 1 ? 's' : ''}`,
      part: Math.round((v.valeur / max) * 100)
    }));
  }

  get nbDossiers(): number {
    return this.stats?.nombreDossiers ?? 0;
  }

  get encaisse(): number {
    return this.stats?.encaisse ?? 0;
  }

  get restes(): number {
    return this.stats?.restesAEncaisser ?? 0;
  }

  get chiffreAffaires(): number {
    return this.stats?.chiffreAffaires ?? 0;
  }

  get parService(): Barre[] {
    return this.barres((this.stats?.dossiersParService ?? []).map((s) => ({ libelle: s.service, valeur: s.nombre })), false);
  }

  get parDestination(): Barre[] {
    return this.barres(
      (this.stats?.dossiersParDestination ?? []).map((s) => ({ libelle: s.destination, valeur: s.nombre })),
      false
    );
  }

  get encaissementsParService(): Barre[] {
    return this.barres(
      (this.stats?.encaissementsParService ?? []).map((s) => ({ libelle: s.service, valeur: s.montant })),
      true
    );
  }

  get paiementsParMois(): Barre[] {
    return this.barres(
      (this.stats?.paiementsParMois ?? []).map((p) => ({
        libelle: MOIS[Number(p.mois.substring(5, 7)) - 1].substring(0, 4) + '.',
        valeur: p.montant
      })),
      true
    );
  }
}
