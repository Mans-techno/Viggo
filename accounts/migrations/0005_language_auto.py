from django.db import migrations, models


def ru_to_auto(apps, schema_editor):
    """«Русский» стоял у всех по умолчанию, а отвечал Viggo на языке ученика. Оставляем это поведение под именем «Авто»;
    английский и таджикский ученики выбирали сами — теперь этот выбор действует всегда."""
    apps.get_model("accounts", "User").objects.filter(language="ru").update(language="auto")


class Migration(migrations.Migration):

    dependencies = [("accounts", "0004_topics_upto")]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="language",
            field=models.CharField(choices=[("auto", "На каком пишу"), ("ru", "Русский"), ("en", "English"), ("tg", "Тоҷикӣ")],
                                   default="auto", max_length=4),
        ),
        migrations.RunPython(ru_to_auto, migrations.RunPython.noop),
    ]
