from odoo import http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal


class TigmiPortal(CustomerPortal):
    @http.route('/my/tigmi-livraisons', type='http', auth='user', website=True)
    def tigmi_livraisons(self, **kwargs):
        member = request.env['coop.adherente'].search(
            [('user_id', '=', request.env.user.id)], limit=1
        )
        values = self._prepare_portal_layout_values()
        values.update({
            'member': member,
            'deliveries': member.livraison_ids.filtered(
                lambda delivery: delivery.state in ('validated', 'paid')
            ).sorted('date', reverse=True) if member else [],
            'page_name': 'tigmi_livraisons',
        })
        return request.render('tigmi_business.portal_livraisons', values)
