# Pack Line Control

> **How early can you see that a project will be late?** A 2% slip is already the alarm. It finds 60% of late projects, against 37% for a 5% limit.

**An early 2% slip is already the alarm.** This desk runs several product programmes at once, from design to pilot build. It shows which one will finish late, who to follow up with first, and which customer payment moves as a result.

**[Step into the battery hall](https://harshpaswanpro.github.io/pack-line-control/)**

![Tour of the battery hall](assets/tour.gif)

## The problem

An EV battery supplier has several customer programmes running together. Each one passes through hardware, firmware, mechanical, procurement, quality and manufacturing. A late enclosure quietly moves the sample build, the safety test, the pilot and the payment tied to it.

A coordinator has to spot that early and raise it with facts. So I asked: **how small a delay is worth raising?**

## What it found

I went back to 1,255 progress reviews of 116 real, finished projects. At each review I rolled the plan forward using only what was known that day, then compared it with how the project really ended. "Late" means more than 5% over the planned length.

These are the 646 reviews from the first half of each project's work:

| Warn when the plan slips by more than | Late projects that got a warning | Fine projects warned for nothing |
|---|---|---|
| 1% | 61% | 38% |
| **2%** | **60%** | **21%** |
| 3% | 50% | 20% |
| 5% | 37% | 19% |
| 10% | 22% | 13% |

- **A 2% limit finds 23 points more late projects than a 5% limit** (likely range 14 to 35), for about 2 points more false alarms.
- **It held up on projects it had not seen.** I chose the limit on half of the projects and checked it on the other half, 200 times. It found 60% against 37%.
- **A small early slip grows.** Projects that slipped by 2% to 5% early on ended a typical 12% over plan.

![Late projects found by each limit](assets/limits.png)

## Use it

```
pip install -e .
pack status                  # every programme, worst first
pack chase                   # tasks to follow up first
pack what-if Ferry 7 10      # what moves if task 7 needs 10 more days
pack actions                 # overdue actions, and what to escalate
pack minutes Loom            # minutes of meeting with owners and dates
pack report                  # Excel tracker, weekly status, chart and page
```

Replace the files in `data/programmes` with your own. Calendar, holidays and limits are in `config.yml`.

`reports/programme_tracker.xlsx` is ready for daily work:

| Sheet | Use |
|---|---|
| Programmes | status by formula, change today's date or the limits in the yellow cells |
| Chase this week | tasks that can move now, biggest expected delay first |
| Actions | type a closing date and the state updates, overdue counts skip holidays |
| Payments | quotations, orders and payments, with dates that follow the plan |
| Plan | every task with planned and expected dates |
| Which limit works | the table above |

See also the [weekly status](reports/weekly_status.md) and an [example of the minutes](reports/minutes_example.md).

## What it checks

- Tasks that wait for each other, or for a task that is not in the plan
- Dates in the future marked as done, and tasks done before they started
- Repeated task numbers, missing columns, and actions for unknown programmes

## Limits

- **Two in five late projects still gave no early warning.** The limit helps, it does not replace a phone call.
- **The study projects are not EV programmes.** Most are construction and IT projects in Europe. Run `pack study` on your own finished programmes before you trust the numbers.
- **The 2% to 5% group is small:** 74 reviews of 24 projects.
- **The follow-up order helps only a little.** 51% of the first five tasks on the list finished more than a week late, against 46% when sorted by due date.
- **The five programmes in the hall are made up** to show the desk at work.

## Data

DSLIB 4.1, Ghent University (Batselier and Vanhoucke, 2015). The project files are not copied here. See [data/README.md](data/README.md) for how to get them.

## Project map

| Path | What is there |
|---|---|
| `src/packline` | plan forecast, warnings, desk, study, workbook and page |
| `tests` | 53 tests, run on every push |
| `config.yml` | calendar, limits, study settings |
| `docs/index.html` | the 3D page, one file, no libraries |

Built with AI assistance. Code is under the MIT licence.

**[See all my projects](https://harshpaswanpro.github.io/)** in one room.
