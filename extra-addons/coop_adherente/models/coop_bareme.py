from odoo import api, fields, models
from odoo.exceptions import ValidationError


class CoopBareme(models.Model):
    _name = 'coop.bareme'
    _description = "Barème d'achat des noix d'argan"
    _order = 'qualite asc, date_debut desc'

    qualite = fields.Selection([
        ('A', 'Qualité A'),
        ('B', 'Qualité B'),
        ('C', 'Qualité C'),
    ], string='Qualité', required=True)
    prix_kg = fields.Float('Prix au kg (MAD)', digits=(10, 2), required=True)
    date_debut = fields.Date(
        'Date de début',
        required=True,
        default=fields.Date.context_today,
    )
    active = fields.Boolean('Actif', default=True)

    @api.depends('qualite', 'prix_kg', 'date_debut')
    def _compute_display_name(self):
        for rec in self:
            qualite_label = dict(self._fields['qualite'].selection).get(rec.qualite, rec.qualite or '')
            date_str = rec.date_debut.strftime('%d/%m/%Y') if rec.date_debut else ''
            rec.display_name = f"{qualite_label} — {rec.prix_kg:.2f} MAD/kg ({date_str})"

    @api.constrains('prix_kg')
    def _check_prix_kg(self):
        for rec in self:
            if rec.prix_kg <= 0:
                raise ValidationError("Le prix au kg doit être strictement positif.")

    @api.constrains('qualite', 'active')
    def _check_single_active_per_qualite(self):
        for rec in self:
            if rec.active:
                doublon = self.search_count([
                    ('qualite', '=', rec.qualite),
                    ('active', '=', True),
                    ('id', '!=', rec.id),
                ])
                if doublon:
                    raise ValidationError(
                        f"Il existe déjà un barème actif pour la qualité {rec.qualite}. "
                        "Veuillez archiver l'ancien barème avant d'en activer un nouveau."
                    )

    @api.model
    def get_bareme_en_vigueur(self, qualite, date_livraison):
        """Retourne le barème applicable pour une qualité et une date données."""
        if not qualite or not date_livraison:
            return self.browse()
        bareme = self.search([
            ('qualite', '=', qualite),
            ('date_debut', '<=', date_livraison),
            ('active', '=', True),
        ], order='date_debut desc, id desc', limit=1)
        if not bareme:
            bareme = self.with_context(active_test=False).search([
                ('qualite', '=', qualite),
                ('date_debut', '<=', date_livraison),
            ], order='date_debut desc, id desc', limit=1)
        return bareme
