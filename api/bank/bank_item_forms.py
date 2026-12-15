"""Bank item definitions, certificate and placeholder relations.

Keep the existing dump-backed lookup semantics, including missing definitions.
"""


def objdef(server, obj_id):
    defs = getattr(server, "entity_defs", None)
    return defs.objs.get(obj_id) if defs is not None else None


def uncert(server, obj_id):
    """Noted obj -> its unnoted form.  [rsmod ObjTypeList.uncert]

    dump.obj marks a noted item with `certtemplate=`; its `certlink=`
    names the unnoted symbol.  Unnoted items also carry `certlink=`
    (pointing the other way), so certtemplate is what identifies a
    note.  Returns obj_id unchanged if it isn't one.
    """
    defs = getattr(server, "entity_defs", None)
    if defs is None:
        return obj_id
    defn = defs.objs.get(obj_id)
    if defn is None or "certtemplate" not in defn.raw:
        return obj_id
    target = defs.objs_by_sym.get(defn.raw.get("certlink"))
    return obj_id if target is None else target.id


def cert(server, obj_id):
    """Unnoted obj -> its bank-note form, or None if it has none.
    [rsmod ObjType.canCert]

        !stackable && certlink > 0 && certtemplate == 0
                   && objvar.isEmpty()

    The objvar clause is NOT enforced: rev-239 dump.obj exposes no
    such field, and obj_charges.py tracks charges by varobj rather
    than by an obj field.  A charged item that live refuses to note
    may be notable here.
    """
    defs = getattr(server, "entity_defs", None)
    if defs is None:
        return None
    defn = defs.objs.get(obj_id)
    if defn is None:
        return None
    raw = defn.raw
    if raw.get("stackable") == "yes":
        return None          # already stackable — nothing to note
    if "certtemplate" in raw:
        return None          # it IS a note
    link = raw.get("certlink")
    if not link:
        return None          # no noted counterpart exists
    target = defs.objs_by_sym.get(link)
    return None if target is None else target.id


def is_placeholder(server, obj_id):
    """[rsmod ObjType.isPlaceholder = placeholdertemplate != 0]

    dump.obj marks the placeholder form with
    `placeholdertemplate=template_for_placeholder`; the real item does
    not carry it.  Both forms carry `placeholderlink` pointing at each
    other, so — exactly as with certlink/certtemplate — the template
    field is what tells the two apart.

    The client's own test is the same relation read the other way:
    [proc,script1272] counts a slot when
    `oc_unplaceholder($obj) ! $obj`.
    """
    defn = objdef(server, obj_id)
    return defn is not None and "placeholdertemplate" in defn.raw


def placeholder_for(server, obj_id):
    """Real obj -> its placeholder form, or None if it has none.
    [rsmod ObjTypeList.placeholder / ObjType.hasPlaceholder]

    19304 objs carry placeholderlink and 9652 carry
    placeholdertemplate, so roughly half the linked objs are the
    placeholders themselves — passing one in returns None rather than
    walking back to the real item.
    """
    defs = getattr(server, "entity_defs", None)
    if defs is None:
        return None
    defn = defs.objs.get(obj_id)
    if defn is None:
        return None
    raw = defn.raw
    if "placeholdertemplate" in raw:
        return None          # it IS a placeholder
    link = raw.get("placeholderlink")
    if not link:
        return None          # no placeholder form exists
    target = defs.objs_by_sym.get(link)
    return None if target is None else target.id
