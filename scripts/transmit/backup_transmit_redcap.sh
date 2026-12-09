#!/usr/bin/env bash
script_dir=`dirname $0`

set -e # exit on error
set -x # echo

# encrypts existing backup file (created by redcap VM) and uploads to AWS
${script_dir}/backup_mariadb

# create and backup encrypted tarball of /fs/storage/redcap/ and upload to AWS
${script_dir}/backup_redcap_files


