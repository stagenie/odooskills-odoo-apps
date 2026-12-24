def migrate(cr, version):
    """Cette version ajoute une vue. Pendant une mise à jour, Odoo 20 la charge avant l'application Site web, dont la
    colonne ``visibility`` est obligatoire : sans valeur par défaut en base, la mise à jour s'arrête."""
    cr.execute("SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema"
               " AND table_name = 'ir_ui_view' AND column_name = 'visibility'")
    if cr.fetchone():
        cr.execute("ALTER TABLE ir_ui_view ALTER COLUMN visibility SET DEFAULT 'public'")
