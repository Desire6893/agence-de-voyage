import { Component } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { SessionService } from '../../core/session.service';
import { IconeComponent } from '../../layout/icone.component';
import { messageErreur } from '../../core/outils';

@Component({
  selector: 'app-connexion',
  imports: [FormsModule, IconeComponent],
  templateUrl: './connexion.component.html',
  styleUrl: './connexion.component.css'
})
export class ConnexionComponent {
  identifiant = '';
  motDePasse = '';
  seSouvenir = false;
  voirMotDePasse = false;
  erreur = '';
  aideOubli = false;
  private envoi = false;

  constructor(private session: SessionService, private router: Router) {
    if (this.session.utilisateur) {
      this.router.navigateByUrl('/tableau-de-bord');
    }
  }

  async connecter(): Promise<void> {
    this.erreur = '';
    if (!this.identifiant.trim() || !this.motDePasse) {
      this.erreur = 'Saisissez votre identifiant et votre mot de passe.';
      return;
    }
    if (this.envoi) {
      return;
    }
    this.envoi = true;
    try {
      await this.session.connecter(this.identifiant, this.motDePasse, this.seSouvenir);
    } catch (e) {
      this.erreur = messageErreur(e);
      return;
    } finally {
      this.envoi = false;
    }
    this.router.navigateByUrl('/tableau-de-bord');
  }
}
