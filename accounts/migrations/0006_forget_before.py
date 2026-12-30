from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0005_language_auto")]
    operations = [migrations.AddField("user", "forget_before", models.DateTimeField(blank=True, null=True))]
