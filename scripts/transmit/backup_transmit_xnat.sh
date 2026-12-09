#!/usr/bin/env bash
script_dir=`dirname $0`

set -e # exit on error
set -x # echo

# encrypts existing backup file (created by XNAT VM) and uploads to AWS
${script_dir}/backup_pgsql.sh

# copy XNAT files to AWS
${script_dir}/transmit_xnat2


