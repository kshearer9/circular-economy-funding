# Output classification

How `analysis/output_types.py` sorts every (type, subtype) pair into
Peer-reviewed, Grey Literature or Other. Scope is `is_output == 1` plus
`PROMOTED_NON_OUTPUT_SUBTYPES`.

The primary test is the Luxembourg/GreyNet document test, meaning a document
produced outside commercial publishing, and whether it was independently
refereed. Departures from a pure document test are justified against Adams,
Smart and Huff (2017) Table 1, a flat catalogue of recognised grey literature
instantiations rather than a credibility ranking.

## Rules

**`NON_LITERATURE_TYPES` to Other.** spinout,
software_and_technical_product, product, research_material,
artistic_and_creative_product and other all fail the document test.

**`PEER_REVIEWED_SUBTYPES` is narrow.** Within `type == 'publication'`, only
article_or_review and data_paper. Report, preprint, working_paper, book,
book_chapter, thesis, editorial, manual and note fall to Grey Literature
rather than counting as peer-reviewed by default.

**`NON_LITERATURE_SUBTYPES` to Other.** erratum and retracted_article, since
neither is new research communication. Also the five policy_influence
subtypes that are roles or activities rather than documents, namely
advisory_committee, guideline_committee, professional_practice, training and
policy_citation. The two policy_influence subtypes that are written
documents, consultation_or_review_contribution and
circular_rapid_advice_or_letter, stay Grey Literature.

**`LITERATURE_SUBTYPE_EXCEPTIONS` to Grey Literature.** Three subtypes Table
1 names directly, carved back out of otherwise-excluded types, namely
database_or_model/dataset ("Data sets"),
intellectual_property/intellectual_property ("Patents") and
artistic_and_creative_product/film_video_or_animation ("Videos").
model_or_algorithm and data_analysis_technique have no Table 1 equivalent and
stay Other.

**`PROMOTED_NON_OUTPUT_SUBTYPES` to Grey Literature.** Subtypes the pipeline
flags as activities but Table 1 names, namely dissemination/
talk_or_presentation, broadcast, magazine_newsletter_or_online_publication
and website_blog_social_media. press_release_conference_or_response has no
Table 1 equivalent and is the weakest justified of the five, kept as the
closest available analogue to a written press release.

## Conference proceedings

conference_proceedings_paper_abstract_or_review is classified as grey
literature, following Table 1's "Conference abstracts". The upstream type
merge bundles full proceedings papers, abstracts and reviews into this one
subtype, with nothing in the finalised data to split them apart again. Some
fraction of what is counted here as grey literature is therefore genuinely
peer-reviewed conference material. This is a limitation of the source data
rather than a judgement about conference papers in general.

## Denominators

Other is excluded from the Peer-reviewed and Grey Literature denominators
entirely rather than shown as a third segment. It appears only in the
full-composition figure. H4's test runs on the document-type-only
base, which excludes Other, not the full `is_output` base used by that
figure.

## Reference

Adams, R. J., Smart, P. and Huff, A. S. (2017) 'Shades of Grey: Guidelines
for Working with the Grey Literature in Systematic Reviews for Management
and Organizational Studies', *International Journal of Management Reviews*,
19(4), pp. 432-454.