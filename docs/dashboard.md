# Packaging the public dashboard

The [public ZIP](../presentation/SportingKC.zip) contains one offline file,
`SportingKC.html`. It keeps all five tabs, including team rating histories,
club comparisons, simulated matchups and aggregate performance measures.

The [dashboard builder](../scripts/build_dashboard.py) produces the full
club version. It embeds individual match records in the HTML. I made the
public preview separately so the supplied match records stay private.

## Prepare the preview

After [building the full dashboard](../README.md#reproduce-the-results),
make a working copy from the repository root.

```bash
mkdir -p outputs/public
cp outputs/SportingKC.html outputs/public/SportingKC.html
```

I made the following edits only in the working copy. The source files
linked below show where each section comes from.

1. In the [HTML](../presentation/dashboard/index.html), remove the entire
   JSON script elements with IDs `review-data` and `history-data`, including
   their contents. Keep `data`, `matchups`, `profiles` and `performance-data`.
2. Remove the sections headed **2026 match replay**, **Season trends** and
   **Match review**. In **How the simulator works**, end the final paragraph
   after the expected points calculation. Change the footer label from
   “Analytics prototype” to “Public preview”.
3. In the embedded [simulator code](../presentation/dashboard/simulator.js),
   remove the `originals` declaration, the `replay` function and its call
   inside `simulate`.
4. In the embedded [team analysis code](../presentation/dashboard/analysis.js),
   remove the line that toggles `kc-review` and the call to `prepareReview`.
   Keep the closing brace of `showAnalysis`. Remove the rest of
   `analysis.js` starting at `const reviewData`. Keep the following
   [performance code](../presentation/dashboard/performance.js).

## Check and package

Inspect the four remaining JSON blocks for match records. Search the
entire working copy for `match_id`, `history-data` and `review-data`.
All three searches should return zero matches. Open the preview offline
and change a selection on each tab. Check that the simulator still works
and that Team Analysis shows the club profile without the review table.

Write a new archive from the checked HTML file. The archive listing should contain only
`SportingKC.html`.

```bash
zip -j -X - outputs/public/SportingKC.html > outputs/public/SportingKC.zip
unzip -l outputs/public/SportingKC.zip
```

After checking the archive, copy it to `presentation/SportingKC.zip`.
Keep the full version in `outputs/`, which Git ignores.
