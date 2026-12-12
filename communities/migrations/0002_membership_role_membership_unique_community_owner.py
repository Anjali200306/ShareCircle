
from django.conf import settings
from django.db import migrations, models


def assign_existing_community_owners(apps, schema_editor):
    Community = apps.get_model("communities", "Community")
    Membership = apps.get_model("communities", "Membership")

    database = schema_editor.connection.alias

    communities = Community.objects.using(database).all()

    for community in communities.iterator():

        membership, created = Membership.objects.using(
            database
        ).get_or_create(
            user_id=community.created_by_id,
            community_id=community.pk,
            defaults={
                "status": "APPROVED",
                "role": "OWNER",
            }
        )

        if not created:
            Membership.objects.using(database).filter(
                pk=membership.pk
            ).update(
                status="APPROVED",
                role="OWNER"
            )


class Migration(migrations.Migration):

    dependencies = [
        ("communities", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="membership",
            name="role",
            field=models.CharField(
                choices=[
                    ("OWNER", "Owner"),
                    ("ADMIN", "Admin"),
                    ("MEMBER", "Member"),
                ],
                default="MEMBER",
                max_length=10,
            ),
        ),

        migrations.RunPython(
            assign_existing_community_owners,
            migrations.RunPython.noop,
        ),

        migrations.AddConstraint(
            model_name="membership",
            constraint=models.UniqueConstraint(
                condition=models.Q(("role", "OWNER")),
                fields=("community",),
                name="unique_community_owner",
            ),
        ),
    ]
