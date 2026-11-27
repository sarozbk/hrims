from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("travel", "0003_travelrequest_validation"),
    ]

    operations = [
        migrations.AddField(
            model_name="travelsettings",
            name="order_template",
            field=models.TextField(blank=True, default=""),
        ),
    ]
