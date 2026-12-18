## New Topic / Documentation Module

- **Topic:** `content/topics/<NN-topic-slug>/`
- **Module File:** `docs/<NN-module>.md`

### Checklist
- [ ] `topic.yaml` conforms to `content/_templates/schemas/topic.schema.json`.
- [ ] Markdown frontmatter includes `title`, `order`, `read_time_minutes`, `difficulty`, and `authors`.
- [ ] Includes defensive / remediation guidance alongside attack methodology.
- [ ] `python scripts/validate_repo.py --strict` passes locally.
