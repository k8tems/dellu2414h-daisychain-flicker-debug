# Repository instructions

## Project purpose

This project investigates flickering on Dell U2414H monitors when DisplayPort
1.2 MST daisy-chaining is enabled, with the eventual goal of identifying a
practical fix.

The Dell monitor hardware and firmware are the primary subject. Work on the
XTW100 programmer, including its desktop client, USB protocol, and embedded
firmware, is supporting work used to acquire, understand, and safely modify or
test the monitor firmware. Do not treat the XTW100 investigation as the
project's ultimate objective.

The repository contains evidence with different confidence levels. Preserve
the distinction between direct observations, reverse-engineering results,
working hypotheses, and externally reported claims.

- The root `README.md` is reserved for the user's human-authored project
  write-up. Do not create, replace, or edit it unless the user explicitly asks
  for that file to be changed.
- Store AI-maintained documentation under `docs/AI/`.
- Do not open, render, inspect, or analyze image files stored in the repository.
  Repository images, especially large phone photographs, consume excessive
  context. Skip linked and unlinked images and infer as much as possible from
  the surrounding text, captions, filenames, and recorded observations. Only
  inspect a repository image when the user explicitly asks for that specific
  image to be visually analyzed.
- Do not fall back to computer-use or UI automation. If an agent determines
  that such a fallback is needed to continue a task, stop the task and ask the
  user to perform or assist with the required action.
- Do not create documentation or README files under `bin/`. If the user adds a
  README anywhere under `bin/`, treat it as a personal note and do not modify
  it unless the user explicitly requests that file to be changed.
- Before planning, creating, or modifying an experiment, read
  [`docs/AI/project_structure/project_structure.md`](docs/AI/project_structure/project_structure.md),
  then follow its link to
  [`experiments_directory.md`](docs/AI/project_structure/experiments_directory.md)
  and follow that document's experiment-group, layout, configuration,
  provenance, and reproducibility rules.
- While conducting an experiment, keep a chronological record in its
  `docs/steps.md`. Record the steps actually taken, including commands or
  scripts run, relevant settings, failed attempts, and deviations from the
  plan. For each decision that changes what you do next, record the
  observation, result, constraint, or user direction that prompted it and
  explain why it led to that action.
- Add `#my-mistake` to an experiment's `docs/steps.md` **only when the user
  explicitly asks to tag that specific mistake as their own**. The tag makes
  those notes easy to find and learn from. Record the original assumption or
  action, how it affected the investigation, what evidence revealed the error,
  and the corrected interpretation or result.
- Before investigating Dell U2414H flickering or firmware, DisplayPort MST,
  XTW100 firmware, or the XTW100 desktop client, read
  [`docs/AI/documentation_structure.md`](docs/AI/documentation_structure.md).
  Use its task-to-document index to identify and read the relevant technical
  documentation before beginning the work.
