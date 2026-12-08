"""Local annotation validation, blind workspace export and append-only submission."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cardioguard.annotation_workflow import AnnotationError, AnnotationRecord, SafeArgumentParser, export_workspace, frozen_hashes, read_json, submit_annotation, validate_disk


def main(argv=None):
    parser = SafeArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command',required=True)
    template = commands.add_parser('validate-template'); template.add_argument('--file',type=Path,required=True)
    validate = commands.add_parser('validate'); validate.add_argument('--package-dir',type=Path,required=True)
    submit = commands.add_parser('submit'); submit.add_argument('--package-dir',type=Path,required=True); submit.add_argument('--file',type=Path,required=True)
    export = commands.add_parser('export'); export.add_argument('--package-dir',type=Path,required=True); export.add_argument('--role',choices=['annotator_a','annotator_b','adjudicator'],required=True); export.add_argument('--output-dir',type=Path,required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'validate-template':
            record = AnnotationRecord.model_validate(read_json(args.file))
            if record.submission_status != 'draft': raise AnnotationError('template_must_be_draft')
            if record.protocol_sha256 != frozen_hashes()['protocol_sha256']: raise AnnotationError('template_protocol_hash_mismatch')
            result = dict(status='valid_draft_structure_only',source_offsets_checked=False,independent_annotations_created=False)
        elif args.command == 'validate': result = validate_disk(args.package_dir)
        elif args.command == 'submit': result = submit_annotation(args.package_dir,read_json(args.file))
        else: result = export_workspace(args.package_dir,args.role,args.output_dir)
    except Exception as exc:
        code = exc.code if isinstance(exc,AnnotationError) else 'schema_or_operation_invalid'
        print(json.dumps(dict(status='rejected',error_code=code,input_values_redacted=True)),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    return 0


if __name__ == '__main__': raise SystemExit(main())
