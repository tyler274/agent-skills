# Shared agent skills

[Linear delivery](.agents/skills/linear-delivery/SKILL.md) and [PR evidence](.agents/skills/pr-with-evidence/SKILL.md) apply across projects. Keep domain rules, build commands and PR templates in the consumer repository.

## Import or update

Use Git and Python 3.10 or newer. Check out a reviewed commit of this repository. Review `sync.py` before running it. Use a feature branch in each consumer.

```sh
git switch --detach <reviewed-commit>
python3 sync.py ../voice-lab ../DabneyMoeWebsite
python3 sync.py --check ../voice-lab ../DabneyMoeWebsite
```

The importer reads the two skills from committed `HEAD`, not uncommitted edits. Commit the ordinary `.agents/skills/` files and `.agents/agent-skills.lock` together via each project's PR. A plain clone includes both skills without network access or a submodule checkout. Mention the skills in the project's agent instructions. Run the project's instruction scanner before merging.

`--check` returns 0 for a match, 1 for drift and 2 for a conflict or error. To reproduce a consumer's version, check out the `revision` from its lock and run the check. A local edit or name collision stops the import before any project is updated. Resolve differences upstream rather than editing generated copies. To roll back, import a previously reviewed revision through another PR.

Run `python3 -B -m unittest -v` after committing changes to the skills. The tests use temporary Git roots and do not push or contact Linear.
