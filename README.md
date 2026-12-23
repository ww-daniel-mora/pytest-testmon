<img src=https://user-images.githubusercontent.com/135344/219700265-0a9b152f-7285-4607-bbce-0c9aeddd520b.svg width=300>

This is a pytest plug-in which automatically selects and re-executes
only tests affected by recent changes. How is this possible in dynamic
language like Python and how reliable is it? Read here: [Determining
affected tests](https://testmon.org/blog/determining-affected-tests/)

## Quickstart

    pip install pytest-testmon

    # build the dependency database and save it to .testmondata
    pytest --testmon

    # change some of your code (with test coverage)

    # only run tests affected by recent changes
    pytest --testmon

To learn more about different options you can use with testmon, please
head to [testmon.org](https://testmon.org)

## Call for opensource projects: try testmon in CI with no effort or risk.

We would like to run testmon within your project, collect data and improve!
We'll prepare the PR for you and set everything up so that no tests are deselected initially.
You can start using the full functionality whenever the reliability and time savings seem right!
Please <a href="https://www.testmon.net/">SIGN UP</a> and we'll contact you shortly.

### Certified proofs on compatible Testmon servers

Set `TESTMON_PROOF_MANIFEST` to a JSON file that maps pytest node IDs to unique
lowercase SHA-256 fingerprints. Generate each fingerprint from the test's identity
and complete inputs, including relevant runtime and external state. Only list a
test when those inputs are known. Other tests keep ordinary Testmon selection.

The same `--tmnet` setup works with serial pytest and xdist `--dist loadfile`.
During collection the controller claims unproved fingerprints and waits for
matching work another run has already claimed. A test is certified only if
setup, call and teardown all pass without an expected-failure result. A skipped
test is never certified. `--testmon-noselect` rechecks recorded proofs instead of
reusing them. Existing clients and servers can continue without a manifest.
