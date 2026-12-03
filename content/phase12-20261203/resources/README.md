# Phase 12 simulation viewer and contribution register

Open `water-lattice.html` in a browser to inspect 40 finite, three-dimensional water-lattice runs. Each case includes its initial state and eight updates. Change the case and time step to see the projection and the numerical values. The file includes its data and can be used offline.

The contribution register counts a change once per stable project key. It verifies the byte length and SHA-256 of each local evidence file, groups decisions by phase, and reports proposed and held work separately. The register only reads the files specified under the selected project root. It has no execution or permission-granting interface. A human reviewer decides whether two descriptions refer to distinct work.

Install the dependencies in a project Python environment. This edition was checked on Windows Python 3.12 with NumPy 2.5.4, jsonschema 4.26.0, packaging 26.3, attrs 26.1.0 and Pydantic 2.14.1. The accompanying tests use temporary files. A minimal JSON register and its evidence file are included for the following commands.

~~~sh
python -m unittest -v test_phase_ledger
python phase_ledger.py example-register.json --evidence-root .
~~~

The example contains one synthetic accepted decision in Phase 12 and zero entries in the other phases. Its totals describe only the example. The test suite covers strict byte counts, evidence hashes, unique identifiers, review attribution and numeric comparison across the integer precision boundary.
