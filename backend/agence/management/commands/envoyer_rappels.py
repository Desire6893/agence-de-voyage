from datetime import date

from django.core.management.base import BaseCommand, CommandError

from agence.rappels import envoyer_rappels


class Command(BaseCommand):
    help = 'Envoie les rappels automatiques de départ (J-7, J-3 et la veille) à l\'agence et aux clients.'

    def add_arguments(self, parser):
        parser.add_argument('--date', help='Faire comme si on était ce jour-là (AAAA-MM-JJ), pour tester.')

    def handle(self, *args, **options):
        jour = None
        if options.get('date'):
            try:
                jour = date.fromisoformat(options['date'])
            except ValueError:
                raise CommandError('Date invalide. Format attendu : AAAA-MM-JJ.')
        envoyes, erreurs = envoyer_rappels(jour)
        for erreur in erreurs:
            self.stderr.write(self.style.ERROR(f'Échec : {erreur}'))
        self.stdout.write(self.style.SUCCESS(f'{envoyes} rappel(s) envoyé(s).'))
