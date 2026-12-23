# repack.sh <wasip2 wheel> <module.wasm> <outdir>  (module replaces the single .so)
set -e
d=$(mktemp -d); ${PY:-python3} -m wheel unpack -q -d $d "$1" 2>/dev/null || ${PY:-python3} -m wheel unpack -d $d "$1" >/dev/null
chmod -R u+rw $d; so=$(find $d -name '*.so'); [ $(echo "$so" | wc -l) = 1 ]
cp --remove-destination "$2" "$so"; mkdir -p "$3" $d.out; ${PY:-python3} -m wheel pack -d $d.out $d/*/ >/dev/null
${PY:-python3} -m wheel tags --remove --platform-tag wasip3_wasm32 $d.out/*.whl >/dev/null
mv $d.out/*.whl "$3"/; rm -rf $d $d.out
