export function createReporter(scope) {
  let passed = 0;
  let failed = 0;

  return {
    check(ok, id, detail = '') {
      const line = `CHECK ${ok ? 'PASS' : 'FAIL'} ${id}${detail ? ' ' + detail : ''}`;
      console.log(line);
      if (ok) {
        passed += 1;
      } else {
        failed += 1;
      }
      return ok;
    },
    summary() {
      const total = passed + failed;
      console.log(`[${scope}] summary: ${passed} passed, ${failed} failed (total ${total} checks)`);
      return failed;
    },
    counts() {
      return { passed, failed };
    },
  };
}
