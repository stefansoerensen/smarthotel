# Brick 1.4 (test fixture)

`Brick-1.4.ttl` is the Brick ontology, version 1.4, as shipped in the `brickschema` 0.8.0 Python
package (`brickschema/ontologies/1.4/Brick.ttl`). Brick is published by the Brick consortium under
the BSD 3-Clause licence (https://github.com/BrickSchema/Brick).

It is used only by tests, to check that the Brick model the platform exports uses classes and
relations Brick defines and passes Brick's SHACL shapes (ADR-0011). The application never loads it.
To move to a newer Brick, replace the file and run the tests.
