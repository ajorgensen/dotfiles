# PR media

Use this guide when adding images or video to a pull request description.

`gh pr edit` (gh ≥ 2.106) can upload images and videos with `--attach`. You don't need the web UI or an external host.

- Add to the end of the current body: `gh pr edit [<number>] --attach ./shot.png`
  - Without a body flag, gh keeps the current body and adds the file to the end.
  - To attach more than one file, repeat `--attach`. The limit is 50 files.
- Alt text: `--attach './shot.png#Login error state'`. Without it, gh uses the filename. Videos show as a player and have no alt text.
- To put media at a specific spot, refer to the local path in the body, for example `![Login error](./shot.png)`, and pass the same file with `--attach`. gh replaces the path with the uploaded URL:
  `gh pr edit 123 --body-file body.md --attach ./shot.png`
  Paths in `--body-file` are relative to that file's directory first, then to the working directory.
- If some uploads fail, gh still updates the PR with the files that uploaded. It exits non-zero and prints the PR URL. Check the output and retry only the failed files.
- If you leave out the PR number, gh uses the PR for the current branch.
- If `gh pr edit --help` doesn't list `--attach`, gh is too old. Tell the user. Don't try to work around it.
