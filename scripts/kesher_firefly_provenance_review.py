"""Review-only screening of an exact C2PA tool report; never a provider receipt.

The caller must obtain the report by running a pinned C2PA verifier against the
exact image bytes and an independently reviewed trust policy. A JSON report is
not itself cryptographic authority; this module is intentionally not wired into
the publication worker or image admission path.
"""
import re


def _codes(rows):
    return {r.get('code') for r in rows if isinstance(r, dict)}


def screen(report):
    """Require trusted active claim and an authenticated Firefly creation chain."""
    result = {'review_only': True, 'publication_authorized': False,
              'provider_receipt': False, 'eligible_for_independent_review': False}
    def hold(code):
        return {**result, 'hold': code}
    if not isinstance(report, dict) or report.get('validation_state') != 'Trusted':
        return hold('C2PA_TRUST_HOLD')
    active = report.get('active_manifest')
    manifests = report.get('manifests') or {}
    m = manifests.get(active) or {}
    v = report.get('validation_results') or {}
    a = v.get('activeManifest') or {}
    required = {'signingCredential.trusted', 'signingCredential.ocsp.notRevoked',
                'claimSignature.validated', 'assertion.dataHash.match'}
    if a.get('failure') or not required <= _codes(a.get('success', [])):
        return hold('ACTIVE_CLAIM_HOLD')
    def signer(manifest):
        sig = manifest.get('signature_info') or {}
        return sig.get('issuer') == 'Adobe Inc.' and sig.get('common_name') in {
            'Adobe Firefly', 'Adobe Firefly C2PA'}
    def actions(manifest):
        return [act for row in manifest.get('assertions', [])
                if row.get('label') == 'c2pa.actions.v2'
                for act in (row.get('data') or {}).get('actions', [])]
    def created(manifest):
        return any(act.get('action') == 'c2pa.created'
                   and act.get('digitalSourceType') == 'http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia'
                   and (act.get('parameters') or {}).get('com.adobe.firefly.operation') == 'text_to_image'
                   for act in actions(manifest))
    if not signer(m):
        return hold('ADOBE_SIGNER_HOLD')
    if not created(m):
        parents = [i for i in m.get('ingredients', []) if i.get('relationship') == 'parentOf']
        if len(parents) != 1:
            return hold('CREATION_LINEAGE_HOLD')
        parent = parents[0].get('active_manifest')
        pm = manifests.get(parent) or {}
        deltas = [d.get('validationDeltas') or {} for d in v.get('ingredientDeltas', [])
                  if any(r.get('code') == 'ingredient.manifest.validated'
                         and r.get('url') == 'self#jumbf=/c2pa/'+str(parent)
                         for r in (d.get('validationDeltas') or {}).get('success', []))]
        if (len(deltas) != 1 or deltas[0].get('failure')
                or not {'ingredient.manifest.validated','signingCredential.trusted',
                        'signingCredential.ocsp.notRevoked'} <= _codes(deltas[0].get('success', []))
                or not signer(pm) or not created(pm)):
            return hold('CREATION_LINEAGE_HOLD')
    return {**result, 'eligible_for_independent_review': True,
            'active_manifest': active, 'hold': 'INDEPENDENT_POLICY_AND_EXACT_RECEIPT_REQUIRED'}


def verify_derivative(review_path):
    """Load preserved evidence once; never treat a path as authority."""
    import json
    from pathlib import Path
    try:
        path = Path(review_path)
        review = json.loads(path.read_bytes())
        d = review['derivation_review_only']
        root = path.parent.resolve()
        def read_exact(key):
            rel = Path(d[key])
            file = (root / rel).resolve()
            if rel.is_absolute() or '..' in rel.parts or not file.is_relative_to(root):
                raise ValueError('unsafe path')
            return file.read_bytes()
        return verify_derivative_bytes(review, read_exact('original_path'),
                                       read_exact('validation_report_path'),
                                       read_exact('derivative_path'))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return verify_derivative_bytes({}, b'', b'', b'')


def verify_derivative_bytes(review, original, report, derivative):
    """Verify the exact immutable byte objects a future adoption port consumes.

    No trust roots, approval or command authority are inferred from the report.
    This primitive never returns a provider candidate or writes a journal.
    """
    import hashlib
    import io
    import json
    import PIL
    from PIL import Image

    result = dict(review_only=True, publication_authorized=False,
                  provider_receipt=False, production_approved=False,
                  independently_signed=False, derivative_verified=False)
    def hold(code):
        return {**result, 'hold': code}
    try:
        d = review['derivation_review_only']
        if (review['review_only'] is not True or review['publication_authorized'] is not False
                or review['provider_receipt'] is not False or d['production_approved'] is not False
                or d['independently_signed'] is not False):
            return hold('AUTHORITY_FLAGS_HOLD')
        if PIL.__version__ != '12.3.0' or d['encoder'] != (
                'Pillow 12.3.0; RGB JPEG quality=95 subsampling=0 optimize=False progressive=False'):
            return hold('ENCODER_HOLD')
        for data, key in ((original, 'original_sha256'),
                          (report, 'validation_report_sha256'),
                          (derivative, 'derivative_sha256')):
            if type(data) is not bytes or not 0 < len(data) <= 8 * 1024 * 1024:
                return hold('EVIDENCE_INVALID')
            if hashlib.sha256(data).hexdigest() != d[key]:
                return hold('EVIDENCE_INVALID')
        if (review['original_sha256'] != d['original_sha256']
                or review['verifier_report_sha256'] != d['validation_report_sha256']
                or review['bytes'] != len(original)):
            return hold('EVIDENCE_BINDING_HOLD')
        report = json.loads(report)
        screening = screen(report)
        if (not screening['eligible_for_independent_review']
                or screening != review['screening']
                or report['active_manifest'] != review['active_manifest']
                or report['validation_state'] != review['validation_state']):
            return hold('C2PA_REPORT_HOLD')
        with Image.open(io.BytesIO(original)) as src:
            src.load()
            w, h = src.size
            if src.format != 'JPEG' or list(src.size) != review['dimensions']:
                return hold('ORIGINAL_GEOMETRY_HOLD')
            k = min(w // 16, h // 9)
            cw, ch = 16*k, 9*k
            x, y = (w-cw)//2, (h-ch)//2
            box = [x, y, x+cw, y+ch]
            if (not k or d['crop_box'] != box or d['dimensions'] != [cw,ch]
                    or d['exact_16_9'] is not True):
                return hold('CROP_GEOMETRY_HOLD')
            out = io.BytesIO()
            src.convert('RGB').crop(tuple(box)).save(
                out, format='JPEG', quality=95, subsampling=0,
                optimize=False, progressive=False)
        with Image.open(io.BytesIO(derivative)) as dst:
            dst.load()
            if dst.format != 'JPEG' or dst.size != (cw,ch):
                return hold('DERIVATIVE_GEOMETRY_HOLD')
        if out.getvalue() != derivative:
            return hold('DERIVATIVE_BYTES_HOLD')
        return {**result, 'derivative_verified': True,
                'hold': 'INDEPENDENT_POLICY_AND_EXACT_RECEIPT_REQUIRED'}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, Image.DecompressionBombError):
        return hold('EVIDENCE_INVALID')


if __name__ == '__main__':
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('review_path')
    args = parser.parse_args()
    result = verify_derivative(args.review_path)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if result['derivative_verified'] else 1)
