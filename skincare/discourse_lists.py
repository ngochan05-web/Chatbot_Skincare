"""Arrange source lists into scoped groups without manufacturing explanations."""
import re
from . import presentation_v2 as v2

STEP=re.compile(r'^(?:Bước|Đêm|Ngày)\s*\d',re.I)
ORDINAL=re.compile(r'^\s*\d+(?:\.\d+)*[.)]\s*(?=[^\W\d_])')

def arrange(source,claims):
    from .discourse import kind,refs_for
    units=v2.units_of(claims)
    marker=lambda u:bool(v2.LIST.match(u['original']) or ORDINAL.match(u['original']) or STEP.match(u['text']))
    if not any(marker(u) for u in units):return None
    preamble=[];groups=[]
    for unit in units:
        if marker(unit):groups.append([unit])
        elif groups:groups[-1].append(unit)
        else:preamble.append(unit)
    # A step label is an ordering constraint, never a catalogue/benefit title.
    ordered=any(STEP.match(u['text']) for u in units)
    references=[ref for u in units for ref in refs_for(u,claims,'complete_source_unit')]
    def paragraph(u):
        # Keep names, punctuation, numbers and source assertions verbatim.
        return u['original'].strip()
    def group_text(group):
        first=group[0];rest=group[1:]
        if rest:
            return '**'+paragraph(first)+'**\n\n'+' '.join(paragraph(u) for u in rest)
        # Preserve original ordinals, including decimal section numbering.
        if STEP.match(first['text']):
            match=re.match(r'^((?:Bước|Đêm|Ngày)\s*\d+(?:\s*\([^)]*\))?\s*:)(.*)$',paragraph(first),re.I)
            if match:return '**'+match.group(1)+'**'+match.group(2)
        # Label + explanation is a source-provided grouping, not a new category.
        match=re.match(r'^([^:]{4,75}):\s+(.{20,})$',paragraph(first))
        if match and not re.search(r'\b(?:nếu|khi|trừ khi)\b',match.group(1),re.I):
            return '**'+match.group(1)+':** '+match.group(2)
        return paragraph(first)
    intro='\n\n'.join(paragraph(u) for u in preamble)
    remaining=groups
    # A named section and all of its explanation can lead a non-procedural
    # answer. Consume it once rather than repeat it below a generic opening.
    moved=[]
    if not ordered and len(groups)>1 and len(groups[0])>1:
        moved=groups[0]
        intro=(intro+'\n\n' if intro else '')+group_text(moved)
        remaining=groups[1:]
    body='\n\n'.join(group_text(g) for g in remaining)
    names_only=all(len(g)==1 and len(g[0]['text'])<160 and not re.search(r':\s',g[0]['text']) for g in groups)
    context_in_source=bool(preamble or moved)
    return dict(intent=kind(source),intro=intro,body=body,segments=units,
        recipe='ordered_source_groups' if ordered else 'source_sections_context_first' if moved else 'source_scoped_list_groups',
        conclusion='',explanation_status='source_groups_organized',explanation_evidence=references,
        source_groups=[[u['claim_index'] for u in g] for g in groups],
        preamble_indices=[u['claim_index'] for u in preamble],
        moved_context_indices=[u['claim_index'] for u in moved],
        review_required=True,
        limitation='Danh sách chỉ cung cấp tên/mục ngắn; không tạo thêm công dụng hoặc cơ chế.' if names_only else None,
        checks=dict(ordered_steps_retained=ordered,source_context=context_in_source,
                    every_source_unit_retained=True,no_duplicate_units=True),
        review_class='concise_list' if names_only else 'organized_list')
