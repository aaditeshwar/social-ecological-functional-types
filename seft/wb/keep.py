"""Waterbody cache fields used by the atlas, farmpond signals, or wb-census.

Annual series stay on the compact JSON document and on waterbody/annual parquet.
Static GeoParquet keeps the attributes below plus admin, geometry, covering bbox,
centroids, derived mws_ids, and typed ZoI columns.
"""

# Census comparison (seft.wb.census); never atlas inputs.
CENSUS_FIELDS = (
    'ref_water_body_type_id_name', 'water_body_nature_name', 'water_body_ownership_name',
    'ref_water_body_in_use_id_name', 'ref_reason_water_body_in_use_id1_name',
    'reason_water_body_in_use_name2', 'reason_water_body_in_use_name3',
    'scheme_status_reason_name', 'filled_up_storage_name', 'filled_up_storage_space_name',
    'storage_capacity_water_body_original', 'storage_capacity_water_body_present',
    'ref_water_body_under_repair_renovation_restoration_id_name',
    'ref_selection_id_water_body_encroached_name', 'ref_selection_id_wua_exists_name',
    'renovation_year', 'construcion_year',
)

# Compact JSON waterbody record (plus years / area / k / kr / krz / geom / centroid / bbox).
WB_JSON_ATTRS = (
    'UID', 'wb_id', 'census_id',
    'area_ored', 'total_area',
    'waterbody_type', 'waterbody_type_name', 'project_name',
    'on_drainage_line', 'max_stream_order', 'max_catchment_area',
    'mws_uid_list', 'covering_village_names',
) + CENSUS_FIELDS

WB_JSON_SERIES = ('years', 'area', 'k', 'kr', 'krz')
WB_JSON_GEO = ('geom', 'centroid', 'bbox')

# Compact JSON ZoI record (plus yearly cropping). Radius is `zoi` (metres).
ZOI_JSON_ATTRS = (
    'UID', 'wb_id', 'zoi', 'zoi_area', 'centre',
)
ZOI_JSON_SERIES = (
    'years', 'cropping_intensity', 'single_cropped_area', 'single_kharif_cropped_area',
    'single_non_kharif_cropped_area', 'doubly_cropped_area', 'triply_cropped_area',
)

# Attributes written onto waterbody/static (not including admin / geo / typed ZoI).
WB_STATIC_ATTRS = (
    'area_ored', 'total_area',
    'waterbody_type', 'waterbody_type_name', 'project_name',
    'on_drainage_line', 'max_stream_order', 'max_catchment_area',
    'mws_uid_list', 'covering_village_names', 'census_id',
) + CENSUS_FIELDS

WB_STATIC_TYPED = (
    'zoi__radius_m', 'zoi__area_ha', 'zoi__cropable_ever_ha',
    'zoi__centre_x', 'zoi__centre_y',
    'centroid_x', 'centroid_y',
)

WB_STATIC_PARQUET_COLUMNS = (
    'wb_id', 'state', 'district', 'tehsil',
) + WB_STATIC_ATTRS + ('mws_ids',) + WB_STATIC_TYPED + ('geometry', 'bbox')

_WB_JSON = frozenset(WB_JSON_ATTRS + WB_JSON_SERIES + WB_JSON_GEO)
_ZOI_JSON = frozenset(ZOI_JSON_ATTRS + ZOI_JSON_SERIES)


def _cropable(z):
    if not z:
        return None
    k = max((k for k in z if k.startswith('total_cropable_area_ever_hydroyear')), default=None)
    if k and z.get(k) is not None:
        return z[k]
    return z['sum'] / 1e4 if z.get('sum') else None


def prune_waterbody(w):
    return {k: w[k] for k in w if k in _WB_JSON}


def prune_zoi(z):
    out = {k: z[k] for k in z if k in _ZOI_JSON}
    ce = _cropable(z)
    if ce is not None:
        out['total_cropable_area_ever_hydroyear'] = ce
    return out


def prune_layers_document(doc):
    if not doc:
        return doc
    out = {k: v for k, v in doc.items() if k not in ('waterbodies', 'zoi')}
    out['waterbodies'] = [prune_waterbody(w) for w in (doc.get('waterbodies') or [])]
    out['zoi'] = [prune_zoi(z) for z in (doc.get('zoi') or [])]
    return out
