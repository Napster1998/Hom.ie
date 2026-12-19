from django.db import migrations


def normalise(eir):
    compact = ''.join((eir or '').split()).upper()
    return compact[:3] + ' ' + compact[3:] if len(compact) == 7 else compact


def normaliseExistingEircodes(apps, schema_editor):
    """Earlier versions saved short Eircodes with a leading space (" D15") and kept the
    user's casing, which stopped them matching searches."""
    for model_name, field in [('listingRaw', 'listing_eir'), ('listing', 'eir_code'), ('mappings', 'eir_code')]:
        model = apps.get_model('Homie', model_name)
        for row in model.objects.all().only('pk', field):
            fixed = normalise(getattr(row, field))
            if fixed != getattr(row, field):
                model.objects.filter(pk=row.pk).update(**{field: fixed})


class Migration(migrations.Migration):

    dependencies = [
        ('Homie', '0018_widen_contact_fields_drop_password'),
    ]

    operations = [
        migrations.RunPython(normaliseExistingEircodes, migrations.RunPython.noop),
    ]
