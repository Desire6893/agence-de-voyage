import django.contrib.auth.models
import django.contrib.auth.validators
import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.CreateModel(
            name='Client',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('civilite', models.CharField(choices=[('Mr', 'Mr'), ('Mme', 'Mme'), ('Mlle', 'Mlle')], default='Mr', max_length=4)),
                ('nom', models.CharField(max_length=100)),
                ('prenom', models.CharField(blank=True, max_length=100)),
                ('telephone', models.CharField(max_length=30)),
                ('email', models.EmailField(blank=True, max_length=254)),
                ('type_piece', models.CharField(default='Passeport', max_length=50)),
                ('numero_piece', models.CharField(max_length=50)),
                ('accepte_rappels', models.BooleanField(default=True)),
                ('date_creation', models.DateField(default=django.utils.timezone.localdate)),
            ],
            options={
                'ordering': ['-id'],
            },
        ),
        migrations.CreateModel(
            name='Utilisateur',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('password', models.CharField(max_length=128, verbose_name='password')),
                ('last_login', models.DateTimeField(blank=True, null=True, verbose_name='last login')),
                ('is_superuser', models.BooleanField(default=False, help_text='Designates that this user has all permissions without explicitly assigning them.', verbose_name='superuser status')),
                ('username', models.CharField(error_messages={'unique': 'A user with that username already exists.'}, help_text='Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.', max_length=150, unique=True, validators=[django.contrib.auth.validators.UnicodeUsernameValidator()], verbose_name='username')),
                ('first_name', models.CharField(blank=True, max_length=150, verbose_name='first name')),
                ('last_name', models.CharField(blank=True, max_length=150, verbose_name='last name')),
                ('email', models.EmailField(blank=True, max_length=254, verbose_name='email address')),
                ('is_staff', models.BooleanField(default=False, help_text='Designates whether the user can log into this admin site.', verbose_name='staff status')),
                ('is_active', models.BooleanField(default=True, help_text='Designates whether this user should be treated as active. Unselect this instead of deleting accounts.', verbose_name='active')),
                ('date_joined', models.DateTimeField(default=django.utils.timezone.now, verbose_name='date joined')),
                ('nom', models.CharField(max_length=100)),
                ('role', models.CharField(choices=[('directrice', 'Directrice'), ('agent', 'Agent'), ('comptable', 'Comptable')], default='agent', max_length=20)),
                ('groups', models.ManyToManyField(blank=True, help_text='The groups this user belongs to. A user will get all permissions granted to each of their groups.', related_name='user_set', related_query_name='user', to='auth.group', verbose_name='groups')),
                ('user_permissions', models.ManyToManyField(blank=True, help_text='Specific permissions for this user.', related_name='user_set', related_query_name='user', to='auth.permission', verbose_name='user permissions')),
            ],
            options={
                'verbose_name': 'utilisateur',
                'ordering': ['id'],
            },
            managers=[
                ('objects', django.contrib.auth.models.UserManager()),
            ],
        ),
        migrations.CreateModel(
            name='Dossier',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('numero', models.CharField(max_length=10, unique=True)),
                ('service', models.CharField(choices=[('Visa', 'Visa'), ('Billet', 'Billet'), ('Hôtel', 'Hôtel'), ('Circuit', 'Circuit')], max_length=20)),
                ('pays', models.CharField(max_length=60)),
                ('ville', models.CharField(max_length=60)),
                ('date_voyage', models.DateField()),
                ('montant_total', models.DecimalField(decimal_places=0, max_digits=14)),
                ('etape', models.PositiveSmallIntegerField(default=2, validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(7)])),
                ('date_creation', models.DateField(default=django.utils.timezone.localdate)),
                ('agent', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='dossiers_geres', to=settings.AUTH_USER_MODEL)),
                ('client', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='dossiers', to='agence.client')),
            ],
            options={
                'ordering': ['-numero'],
            },
        ),
        migrations.CreateModel(
            name='Echeance',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('type', models.CharField(choices=[('Limite de paiement', 'Limite de paiement'), ('Dépôt visa', 'Dépôt visa'), ('Départ', 'Départ'), ('Relance', 'Relance')], max_length=30)),
                ('date', models.DateField()),
                ('action', models.CharField(max_length=200)),
                ('traitee', models.BooleanField(default=False)),
                ('dossier', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='echeances', to='agence.dossier')),
                ('responsable', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='echeances', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['date', 'id'],
            },
        ),
        migrations.CreateModel(
            name='Historique',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(max_length=255)),
                ('date_heure', models.DateTimeField(default=django.utils.timezone.now)),
                ('dossier', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='historiques', to='agence.dossier')),
                ('utilisateur', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='historiques', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-date_heure', '-id'],
            },
        ),
        migrations.CreateModel(
            name='ModelePiece',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('nom', models.CharField(max_length=100)),
                ('service', models.CharField(choices=[('Visa', 'Visa'), ('Billet', 'Billet'), ('Hôtel', 'Hôtel'), ('Circuit', 'Circuit')], max_length=20)),
                ('pays', models.CharField(default='*', max_length=60)),
            ],
            options={
                'ordering': ['service', 'pays', 'id'],
                'constraints': [models.UniqueConstraint(fields=('nom', 'service', 'pays'), name='modele_piece_unique')],
            },
        ),
        migrations.CreateModel(
            name='Paiement',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('montant', models.DecimalField(decimal_places=0, max_digits=14)),
                ('date', models.DateField(default=django.utils.timezone.localdate)),
                ('moyen', models.CharField(choices=[('Espèces', 'Espèces'), ('Wave / Mobile Money', 'Wave / Mobile Money'), ('Virement', 'Virement')], max_length=30)),
                ('type', models.CharField(choices=[('Acompte', 'Acompte'), ('Versement', 'Versement'), ('Solde', 'Solde')], max_length=20)),
                ('numero_recu', models.CharField(max_length=12, unique=True)),
                ('date_heure_saisie', models.DateTimeField(default=django.utils.timezone.now)),
                ('dossier', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='paiements', to='agence.dossier')),
                ('utilisateur', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='paiements_enregistres', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-date_heure_saisie', '-id'],
            },
        ),
        migrations.CreateModel(
            name='DechargeVisa',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('lieu', models.CharField(default='Abidjan', max_length=60)),
                ('date_signature', models.DateField(default=django.utils.timezone.localdate)),
                ('montant_verse', models.DecimalField(decimal_places=0, max_digits=14)),
                ('nom_payeur', models.CharField(max_length=150)),
                ('piece_identite', models.CharField(max_length=120)),
                ('nom_candidat', models.CharField(max_length=150)),
                ('destination_visa', models.CharField(max_length=120)),
                ('nombre_exemplaires', models.PositiveSmallIntegerField(default=2)),
                ('paiement', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='decharge', to='agence.paiement')),
            ],
            options={
                'verbose_name': 'décharge de visa',
                'verbose_name_plural': 'décharges de visa',
            },
        ),
        migrations.CreateModel(
            name='Piece',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('statut', models.CharField(choices=[('reçue', 'Reçue'), ('manquante', 'Manquante')], default='manquante', max_length=20)),
                ('date_reception', models.DateField(blank=True, null=True)),
                ('dossier', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='pieces', to='agence.dossier')),
                ('modele', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='pieces', to='agence.modelepiece')),
            ],
            options={
                'ordering': ['dossier', 'id'],
            },
        ),
        migrations.CreateModel(
            name='Reservation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('type', models.CharField(choices=[('Visa', 'Visa'), ('Billet', 'Billet'), ('Hôtel', 'Hôtel'), ('Circuit', 'Circuit'), ('Autre', 'Autre')], max_length=20)),
                ('fournisseur', models.CharField(max_length=120)),
                ('date_debut', models.DateField()),
                ('date_fin', models.DateField(blank=True, null=True)),
                ('montant', models.DecimalField(decimal_places=0, max_digits=14)),
                ('etat', models.CharField(choices=[('En attente', 'En attente'), ('Confirmée', 'Confirmée'), ('Annulée', 'Annulée')], default='En attente', max_length=20)),
                ('dossier', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='reservations', to='agence.dossier')),
            ],
            options={
                'ordering': ['date_debut', 'id'],
            },
        ),
        migrations.CreateModel(
            name='RappelEnvoye',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('palier', models.PositiveSmallIntegerField()),
                ('destinataire', models.CharField(choices=[('agence', 'Agence'), ('client', 'Client')], max_length=10)),
                ('adresse', models.EmailField(max_length=254)),
                ('date_envoi', models.DateTimeField(default=django.utils.timezone.now)),
                ('dossier', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='rappels', to='agence.dossier')),
            ],
            options={
                'verbose_name': 'rappel envoyé',
                'verbose_name_plural': 'rappels envoyés',
                'ordering': ['-date_envoi'],
                'constraints': [models.UniqueConstraint(fields=('dossier', 'palier', 'adresse'), name='rappel_unique')],
            },
        ),
    ]
