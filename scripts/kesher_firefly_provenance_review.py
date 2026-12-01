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
