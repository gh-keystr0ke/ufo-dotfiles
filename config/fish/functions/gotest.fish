function gotest --description "Go tests as tree: package -> tests (✓/✗) with failure details"
    set -l pkgs (go list -f '{{if or (gt (len .TestGoFiles) 0) (gt (len .XTestGoFiles) 0)}}{{.ImportPath}}{{end}}' ./...)
    if test (count $pkgs) -eq 0
        echo "No test packages found"
        return 0
    end

    go test -json -count=1 $argv $pkgs | jq -r '
      def ico(a):
        if a=="pass" then "✓"
        elif a=="fail" then "✗"
        elif a=="skip" then "∅"
        else "•" end;

      [inputs] as $ev
      | ($ev
          | map(select(.Action=="output" and (.Test? != null)))
          | reduce .[] as $e ({}; .[$e.Package][$e.Test] = ((.[$e.Package][$e.Test] // "") + ($e.Output // "")))
        ) as $out
      | ($ev
          | map(select((.Test? != null) and (.Action=="pass" or .Action=="fail" or .Action=="skip")))
          | reduce .[] as $e ({}; .[$e.Package] = ((.[$e.Package] // []) + [{
              test: $e.Test, action: $e.Action, elapsed: ($e.Elapsed // null)
            }]))
        ) as $tests
      | ($ev
          | map(select((.Test? == null) and (.Action=="pass" or .Action=="fail" or .Action=="skip")))
          | reduce .[] as $e ({}; .[$e.Package] = $e.Action)
        ) as $pkgstatus
      | ($tests | keys_unsorted[]) as $pkg
      | (
          (ico($pkgstatus[$pkg] // "pass") + " " + $pkg + ":"),
          ($tests[$pkg][] | ("  " + ico(.action) + " " + .test + (if .elapsed!=null then " ("+(.elapsed|tostring)+"s)" else "" end))),
          ($tests[$pkg][] | select(.action=="fail")
             | ($out[$pkg][.test] // "")
             | split("\n")
             | .[]
             | select(length>0)
             | "    " + .),
          ""
        )
    '
end
