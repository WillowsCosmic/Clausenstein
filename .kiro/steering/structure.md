# Project Structure

```
/Clausenstein/
├── /backend/
│   ├── models.py      # Pydantic models (single source of truth)
│   ├── schema.json    # exported JSON schema
│   ├── /extract/
│   ├── /checks/
│   ├── /report/
│   └── /cli/
├── /frontend/
├── /samples/          # clean.txt, buggy.txt, real.txt + expected findings
├── /tests/
│   └── /fixtures/     # saved extraction JSON per sample
└── /.kiro/            # specs, steering, hooks (commit this)
```