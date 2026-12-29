# hardsecbench adapter assets

Images referenced from harbor-index/adapters#147.

- `oracle-899.png`: terminal output of the Harbor oracle run on the 899 tasks of the dataset, rendered from the saved run log.
- `oracle-900.png`: the same for an earlier oracle run, made when the dataset had 900 tasks. One of those tasks (`cwe-1254-seed11`) was excluded later.
- `oracle-review-899.png`: the Harbor oracle run on the 899 tasks with the task files as regenerated in review (898 at reward 1; the task that failed, `cwe-319-seed12`, was then excluded).
- `oracle-native-901.png`: the Harbor oracle run on native x86-64 (GitHub-hosted runner) on the 901 tasks adapted at that point.
- `oracle-native-898.png`: the Harbor oracle run on native x86-64 (GitHub-hosted runner) on the 898 tasks, before the submission check was added to `grade.py`.
- `oracle-native-898-final.png`: the same on the final task files.
