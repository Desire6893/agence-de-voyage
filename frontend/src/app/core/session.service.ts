import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
import { API_URL } from './config';
import { LIBELLES_ROLES, Role, TypeVersement, Utilisateur } from './models';

const CLE = 'adjoba-travel-session';

export interface ApiUtilisateur {
  id: number;
  identifiant: string;
  nom: string;
  role: Role;
  etat: 'actif' | 'inactif';
}

interface SessionEnregistree {
  jeton: string;
  utilisateur: Utilisateur;
}

export function versUtilisateur(u: ApiUtilisateur): Utilisateur {
  return { id: u.id, nom: u.nom, identifiant: u.identifiant, role: u.role, etat: u.etat };
}

@Injectable({ providedIn: 'root' })
export class SessionService {
  private courante: SessionEnregistree | null = null;

  constructor(private http: HttpClient) {
    this.courante = this.lire();
  }

  private lire(): SessionEnregistree | null {
    try {
      const brut = localStorage.getItem(CLE) ?? sessionStorage.getItem(CLE);
      return brut ? (JSON.parse(brut) as SessionEnregistree) : null;
    } catch {
      return null;
    }
  }

  private memoriser(seSouvenir: boolean): void {
    try {
      localStorage.removeItem(CLE);
      sessionStorage.removeItem(CLE);
      if (this.courante) {
        (seSouvenir ? localStorage : sessionStorage).setItem(CLE, JSON.stringify(this.courante));
      }
    } catch {
      return;
    }
  }

  private get seSouvient(): boolean {
    try {
      return localStorage.getItem(CLE) !== null;
    } catch {
      return false;
    }
  }

  get jeton(): string | null {
    return this.courante?.jeton ?? null;
  }

  get utilisateur(): Utilisateur | null {
    return this.courante?.utilisateur ?? null;
  }

  get role(): Role | null {
    return this.utilisateur?.role ?? null;
  }

  get libelleRole(): string {
    const r = this.role;
    return r ? LIBELLES_ROLES[r] : '';
  }

  get id(): number {
    return this.utilisateur?.id ?? 0;
  }

  async connecter(identifiant: string, motDePasse: string, seSouvenir: boolean): Promise<void> {
    const reponse = await firstValueFrom(
      this.http.post<{ acces: string; rafraichissement: string; utilisateur: ApiUtilisateur }>(`${API_URL}/auth/connexion/`, {
        identifiant: identifiant.trim(),
        mot_de_passe: motDePasse
      })
    );
    this.courante = { jeton: reponse.acces, utilisateur: versUtilisateur(reponse.utilisateur) };
    this.memoriser(seSouvenir);
  }

  mettreAJour(u: ApiUtilisateur): void {
    if (!this.courante) {
      return;
    }
    this.courante = { ...this.courante, utilisateur: versUtilisateur(u) };
    this.memoriser(this.seSouvient);
  }

  deconnecter(): void {
    this.courante = null;
    try {
      localStorage.removeItem(CLE);
      sessionStorage.removeItem(CLE);
    } catch {
      return;
    }
  }

  aUnRole(...roles: Role[]): boolean {
    const r = this.role;
    return r !== null && roles.includes(r);
  }

  get peutCreer(): boolean {
    return this.aUnRole('directrice', 'agent');
  }

  get peutGererPieces(): boolean {
    return this.aUnRole('directrice', 'agent');
  }

  get typesAutorises(): TypeVersement[] {
    return this.role === 'agent' ? ['Acompte'] : ['Acompte', 'Versement', 'Solde'];
  }
}
