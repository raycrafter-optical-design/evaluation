# Optiland: SF5, SF10 and SF11 (patch)

The problem, its reproduction and the upstream links are issue 17 in
[`../optiland_issues_found.md`](../optiland_issues_found.md): filed as
[optiland #1261](https://github.com/optiland/optiland/issues/1261), with the fix as
[PR #1262](https://github.com/optiland/optiland/pull/1262), whose description says how it was
tested.

This folder keeps only the patch of that PR,
`0001-fix-materials-load-Schott-SF5-SF10-and-SF11-not-thei.patch`. To apply it in a checkout of
a fork of Optiland:

```
git switch -c old-schott-sf-glasses origin/master
git am "<path to the patch>"
```
