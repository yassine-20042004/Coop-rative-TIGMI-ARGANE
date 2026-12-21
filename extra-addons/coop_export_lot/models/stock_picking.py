from odoo import models
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def button_validate(self):
        eu_group = self.env.ref('base.europe', raise_if_not_found=False)
        eu_countries = eu_group.country_ids if eu_group else self.env['res.country']

        for picking in self:
            if picking.picking_type_code != 'outgoing':
                continue
            country = picking.partner_id.country_id
            if not country or country.code == 'MA':
                continue

            is_eu = country in eu_countries
            lots = picking.move_line_ids.mapped('lot_id')
            for lot in lots:
                if lot.resultat_analyse == 'non_conforme':
                    raise UserError(
                        f"Livraison export refusée : le lot {lot.name} ({lot.product_id.display_name}) "
                        "est non conforme aux analyses qualité."
                    )
                is_coop_tracked = bool(
                    lot.pays_destination_id or lot.analyse_ids or lot.livraison_origine_ids or lot.export_state != 'draft'
                )
                if is_coop_tracked and lot.resultat_analyse != 'conforme':
                    raise UserError(
                        f"Livraison export refusée : le lot {lot.name} ne dispose pas encore "
                        "d'une analyse laboratoire conforme."
                    )
                if is_eu and is_coop_tracked and (not lot.certificat_bio_num or not lot.certificat_bio_date):
                    raise UserError(
                        f"Livraison vers l'Union européenne ({country.name}) refusée : "
                        f"le certificat bio est obligatoire pour le lot {lot.name}."
                    )
        return super().button_validate()
