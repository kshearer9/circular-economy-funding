# Who funds circular economy research in the UK?

A comparison of publicly funded circular economy research in two high-waste sectors, **fashion and textiles** and **construction and demolition**. It looks at who pays for the research, where the money goes, who works together and what gets produced.

This repository contains the analysis for my Master of Data Science (MDS) thesis at Durham University (2026).

## Key findings

| | Fashion and textiles | Construction and demolition |
|---|---|---|
| Projects | 133 | 189 |
| Total funding | £61.8M | £86.1M |
| Median funding per project | £98,051 | £159,570 |
| Outputs | 727 | 1,320 |

**The two sectors rely on different funders.** Innovate UK leads over half of fashion projects. Construction gets a much bigger share from EPSRC, the engineering research council.

![Share of each sector's projects by lead funder](results/figures/funders.png)

**Fashion research draws on a wider mix of disciplines.** Engineering accounts for 53% of fashion projects, against 73% in construction. Fashion has larger shares of chemical engineering, business and computer science. The same pattern holds within the two largest funders, Innovate UK and EPSRC, so it is not only down to who funds the work.

![Disciplines of funded projects in each sector](results/figures/disciplines_funded.png)

**Construction gets more per project, but the gap is small.** The difference is statistically significant (Mann-Whitney U, p = .041), but the effect is small (r = .12).

**Fashion research is less visible in journals.** 68% of its outputs are grey literature, such as talks, reports and media, against 44% in construction. Judging the sector on journal papers alone would miss most of what it produces.

**There was no clear difference in collaboration.** This was true for both organisations (p = .64) and researchers (p = .07). Most of fashion's links between organisations come from a single project with 21 organisations, Autosort for Circular Textiles.

![Map of funding by organisation in each sector](results/figures/funding_map.png)

*Circle area shows total funding. Only organisations with a known location are shown, which covers 45% of fashion projects and 56% of construction projects. UKRI does not record how funding is split, so each partner is credited with the full project amount.*

## Methodology

1. **Project selection.** Projects were identified by keyword in a database of 1,640 UKRI-funded circular economy projects, and every match was reviewed by hand. This reduced fashion from 165 matches to 133, and construction from 234 to 189.
2. **Comparison.** The sectors were compared on funding, organisations, disciplines and outputs.
3. **Choosing a measure of collaboration.** UKRI has its own field for reporting collaborations, so this was checked first. Only 14% of fashion projects and 12% of construction projects had one, and those projects reported far more outcomes of every kind (an average of 93 against 1 in fashion, and 62 against 4 in construction). The field reflects how much a project reports rather than how much it collaborates, so networks of shared projects and outputs were used instead.
4. **Statistical testing.** Six differences between the sectors were tested, with methods chosen to suit the data. Funding is highly skewed, so it was compared with a Mann-Whitney U test. Collaboration was compared with a permutation test that shuffles whole projects 10,000 times, because people on the same project are not independent of each other.

| Compared | Result |
|---|---|
| Number of projects | 42% more in construction |
| Number of outputs | 82% more in construction |
| Funding per project | Higher in construction, small effect |
| Collaboration between organisations | No significant difference |
| Collaboration between researchers | No significant difference |
| Share of grey literature | Higher in fashion |

All of these tests are one-sided.

## Limitations

- **A few projects produce most of the outputs.** One project accounts for 39% of fashion's outputs, counting talks and media, and three account for 65%. The output tests treat each output as independent, so those two results are less certain than their p-values suggest.
- **Outputs are mostly self-reported** by the researchers, so the counts partly reflect how carefully each project reports.
- **Keyword searches miss things**, especially projects that do not describe themselves as circular economy research.
- **Disciplines were mostly assigned by a text classifier.** Design subjects count as engineering, so fashion's engineering share may be overstated.
- **It only covers UKRI funding**, not private, charity or most international funding.
- **44 of the 322 project records have no funding value**, so they are left out of the funding figures.
- **Nine projects belong to both sectors** and are counted in each.

## Usage

Needs Python 3.11 or later.

```bash
pip install -r requirements.txt
python run_all.py
```

This recreates the funding, organisation and output results in `results/`. Any script can also be run on its own, such as `python analysis/funders.py`.

| Script | Question |
|---|---|
| `overview.py` | How big is each sector? |
| `funders.py` | Who funds it? |
| `funding_types.py` | What kinds of grant? |
| `funding_per_project.py` | Does one sector get more per project? |
| `organisations.py` | Where does the funding go? |
| `collaboration_field.py` | Can UKRI's own collaboration field be trusted? |
| `organisation_network.py` | Who works together? |
| `output_types.py` | What does the research produce? |

The researcher network and discipline results rely on data that cannot be shared. The code is available to read in [`analysis/full_data/`](analysis/full_data), and its results are in `results/`.

## Data

[`data/`](data) has the project and organisation records, which come from UKRI's [Gateway to Research](https://gtr.ukri.org). Publications were also matched in OpenAlex, Scopus and Web of Science. Those records are not included because of licensing and because they name individual researchers, so outputs are given as counts only.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). The map outline is from [Natural Earth](https://www.naturalearthdata.com), which is public domain.

## Credits

The sector selection, analysis and charts are my own work. The underlying database was a team project with James Davies-Stokes and Yajun Xiong. I worked on collecting the UKRI data, linked the projects to their outputs in OpenAlex and Scopus, and cleaned and merged the datasets. The organisation matching and discipline classification used here are James's work.

The organisation network diagrams were made in [VOSviewer](https://www.vosviewer.com).
