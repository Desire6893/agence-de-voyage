import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';
import { API_URL } from './config';
import { SessionService } from './session.service';

const CONNEXION = `${API_URL}/auth/connexion/`;

export const jetonInterceptor: HttpInterceptorFn = (requete, suivant) => {
  const session = inject(SessionService);
  const router = inject(Router);
  const estConnexion = requete.url === CONNEXION;
  const jeton = session.jeton;
  const envoyee = jeton && !estConnexion ? requete.clone({ setHeaders: { Authorization: `Bearer ${jeton}` } }) : requete;
  return suivant(envoyee).pipe(
    catchError((erreur: unknown) => {
      if (erreur instanceof HttpErrorResponse && erreur.status === 401 && !estConnexion) {
        session.deconnecter();
        router.navigateByUrl('/connexion');
      }
      return throwError(() => erreur);
    })
  );
};
