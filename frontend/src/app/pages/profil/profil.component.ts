import { Component } from '@angular/core';
import { FormsModule, NgForm } from '@angular/forms';
import { Router } from '@angular/router';
import { DonneesService } from '../../core/donnees.service';
import { SessionService } from '../../core/session.service';
import { messageErreur } from '../../core/outils';

@Component({
  selector: 'app-profil',
  imports: [FormsModule],
  templateUrl: './profil.component.html'
})
export class ProfilComponent {
  actuel = '';
  nouveau = '';
  confirmation = '';
  message = '';
  erreur = '';

  constructor(public session: SessionService, private donnees: DonneesService, private router: Router) {}

  async changer(form: NgForm): Promise<void> {
    this.message = '';
    this.erreur = '';
    const u = this.session.utilisateur;
    if (!u || form.invalid) {
      form.control.markAllAsTouched();
      return;
    }
    if (this.nouveau !== this.confirmation) {
      this.erreur = 'Les deux nouveaux mots de passe ne sont pas identiques.';
      return;
    }
    try {
      this.message = await this.donnees.changerMotDePasse(this.actuel, this.nouveau, this.confirmation);
      form.resetForm();
    } catch (e) {
      this.erreur = messageErreur(e);
    }
  }

  deconnecter(): void {
    this.session.deconnecter();
    this.router.navigateByUrl('/connexion');
  }
}
