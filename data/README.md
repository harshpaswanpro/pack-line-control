# Data

## programmes/

Made up for this project. No real customer, product, date or amount is in these files.

| File | One row is |
|---|---|
| `programmes.csv` | a programme: product and customer |
| `plan.csv` | a task: planned dates, links such as `3FS` or `8SS+2`, and what is known today |
| `actions.csv` | an action from a meeting: owner, due date, closing date, and whether a customer is waiting |
| `money.csv` | a quotation, order or payment. Give it a task number and its date follows that task |

## The study

The study uses DSLIB 4.1, a library of 235 real project files from Ghent University.
It has no open licence that I could find, so the files are not copied here. Only the figures I calculated are, in `reports/results.json`.

To run it again:

1. Download `DSLIB4.1.zip` from the [DSLIB releases page](https://github.com/MarioVanhoucke/DSLIB-Dynamic-Scheduling-Empirical-Project-Library) and unpack it.
2. Run `pack study <folder>`. It takes a minute or two.

I kept projects that were finished, had real tracking data (graded G or Y by the authors) and had at least three reviews: 116 projects and 1,255 reviews.

Source: Batselier, J. and Vanhoucke, M. (2015). Construction and evaluation framework for a real-life project database. *International Journal of Project Management*, 33(3), 697-710. https://doi.org/10.1016/j.ijproman.2014.09.004
