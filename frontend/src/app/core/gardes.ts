import { inject } from '@angular/core';
import { ActivatedRouteSnapshot, CanActivateFn, Router } from '@angular/router';
import { SessionService } from './session.service';
import { DonneesService } from './donnees.service';
import { Role } from './models';

export const connecteGuard: CanActivateFn = async () => {
  const session = inject(SessionService);
  const donnees = inject(DonneesService);
  const router = inject(Router);
  if (!session.utilisateur) {
    return router.parseUrl('/connexion');
  }
  try {
    await donnees.pret();
  } catch {
    return session.utilisateur ? true : router.parseUrl('/connexion');
  }
  return session.utilisateur ? true : router.parseUrl('/connexion');
};

export const roleGuard: CanActivateFn = (route: ActivatedRouteSnapshot) => {
  const session = inject(SessionService);
  const roles = (route.data['roles'] ?? []) as Role[];
  if (!roles.length || session.aUnRole(...roles)) {
    return true;
  }
  return inject(Router).createUrlTree(['/acces-refuse']);
};
