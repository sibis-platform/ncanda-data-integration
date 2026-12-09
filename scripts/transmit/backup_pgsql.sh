#!/bin/bash -l 
cur_dir=`dirname $0`
backup_src=/fs/storage/backups/xnat-postgres
backup_lock=/fs/storage/ncanda_xnat_backup.lock
retain_local_copy=${1:-1}
skip_existing=${1:-0}
backup_db_file_glob="xnat-postgres-*.sql.xz"
aes_extension=".aes"
postgres_subdir=xnat-postgres
s3_backups_to_retain=10
local_backups_to_retain=10

## Load common utils
source $cur_dir/transmit_utils

if [[ -e "$backup_lock" ]]; then
  printf 'Lockfile: %s exists, aborting.\n' "$backup_lock"
  exit 0
else
  printf '%s\n%s\n' "$START_TIME" "$$" > $backup_lock
fi

function remove_lock() {
  rm -rf $backup_lock
  exit 0
}
trap "remove_lock" EXIT

TRAP_DELETE=
function trap_delete_incomplete() {
  if [[ -n "${TRAP_DELETE}" ]]; then
    echo Deleting incomplete file: ${TRAP_DELETE}
    rm ${TRAP_DELETE}
  fi
}
trap trap_delete_incomplete INT

function backup_and_rotate() {
  fq_spec=$1
  fq_aes_spec="${fq_spec}${aes_extension}"
  aes_glob=`basename "${fq_aes_spec}"` 

  printf "backup_and_rotate: fq_spec=${fq_spec}, aes_glob=${aes_glob}\n"

  # get most recent archive
  archive_file=$(ls -t ${fq_spec} 2> /dev/null | grep -v "\-latest" | head -n 1)
  archive_file_aes="${archive_file}${aes_extension}"

  if [[ -z "${archive_file}" ]]; then
    printf 'ERROR: No recent archives found\n' 
    exit 1
  fi

  if [ -f "${archive_file_aes}" ]; then
    printf "INFO: Latest archive already encrypted: ${archive_file_aes}\n"
  else
    TRAP_DELETE="${archive_file_aes}"
    printf "INFO: encrypting archive before upload: ${archive_file_aes}\n"
    aespipe -P ${HOME}/aes/keys -e aes256 < "${archive_file}" > "${archive_file_aes}"
    if [ $? -ne 0 ]; then
      trap_delete_incomplete
      exit 1
    fi
    TRAP_DELETE=
  fi

  set -e
  upload_to_s3_subdir $archive_file_aes ${retain_local_copy} ${postgres_subdir} ${skip_existing}
  set +e
  delete_oldest_files_s3 ${postgres_subdir} ${aes_glob} ${s3_backups_to_retain}
  delete_oldest_files "${fq_aes_spec}" ${local_backups_to_retain}
  printf "\n"
}

backup_and_rotate "${backup_src}/${backup_db_file_glob}"



