from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('products', '0006_productvariant_image'),
    ]

    operations = [
        migrations.DeleteModel(
            name='ProductMedia',
        ),
    ]
