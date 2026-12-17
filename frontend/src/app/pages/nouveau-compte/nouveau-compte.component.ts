import { Component } from '@angular/core';
import { FormsModule, NgForm } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { DonneesService } from '../../core/donnees.service';
import { LIBELLES_ROLES, Role, Utilisateur } from '../../core/models';
import { messageErreur } from '../../core/outils';

@Component({
  selector: 'app-nouveau-compte',
  imports: [FormsModule, RouterLink],
  templateUrl: './nouveau-compte.component.html'
})
export class NouveauCompteComponent {
  nom = '';
  identifiant = '';
  motDePasse = '';
  role: Role = 'agent';
  roles: Role[] = ['directrice', 'agent', 'comptable'];
  libelles = LIBELLES_ROLES;
  erreur = '';
  private envoi = false;

  constructor(private donnees: DonneesService, private router: Router) {}

  async enregistrer(form: NgForm): Promise<void> {
    this.erreur = '';
    if (form.invalid) {
      form.control.markAllAsTouched();
      return;
    }
    if (this.envoi) {
      return;
    }
    this.envoi = true;
    let u: Utilisateur;
    try {
      u = await this.donnees.ajouterUtilisateur({
        nom: this.nom.trim(),
        identifiant: this.identifiant.trim(),
        motDePasse: this.motDePasse,
        role: this.role
      });
    } catch (e) {
      this.erreur = messageErreur(e);
      return;
    } finally {
      this.envoi = false;
    }
    this.router.navigate(['/utilisateurs'], { queryParams: { message: `Compte créé pour ${u.nom}` } });
  }
}
