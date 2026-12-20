if status is-interactive
    SHELL=(status fish-path) keychain --eval --quiet ~/.ssh/id_rsa | source
end



function __add_path_if_dir --argument-names dir
    if test -d "$dir"
        if not contains -- "$dir" $PATH
            set -gx PATH "$dir" $PATH
        end
    end
end

__add_path_if_dir "$HOME/.local/bin"
__add_path_if_dir "$HOME/.lmstudio/bin"
functions --erase __add_path_if_dir

function sysfetch
    if type -q neofetch
        neofetch
        echo
    end

    if test -r /proc/net/dev
        awk 'NR>2 {
            rx += $2
            tx += $10
        }
        END {
            printf "Network (total): RX %.2f GiB / TX %.2f GiB\n",
            rx/1024/1024/1024, tx/1024/1024/1024
        }' /proc/net/dev
    end

    if type -q iostat
        iostat -d | awk '$1 ~ /^(sd[a-z]|nvme[0-9]n[0-9])$/ {
            read += $6
            write += $7
        }
        END {
            printf "Disk (total): Read %.2f GiB / Write %.2f GiB\n",
            read/1024/1024, write/1024/1024
        }'
    end
end

function __dotfiles_repo
    if set -q DOTFILES_REPO
        echo $DOTFILES_REPO
        return 0
    end

    for candidate in "$HOME/dotfiles" "$HOME/.dotfiles" "$HOME/backup/dotfiles"
        if test -x "$candidate/bin/save"; and test -x "$candidate/bin/rollback"
            echo $candidate
            return 0
        end
    end

    return 1
end

function dotsave --description "Save dotfiles snapshot"
    set -l repo (__dotfiles_repo)
    if test -z "$repo"
        echo "dotsave: set DOTFILES_REPO or clone dotfiles to ~/dotfiles" 1>&2
        return 1
    end

    "$repo/bin/save" $argv
end

function dotrollback --description "Restore dotfiles from a git target"
    set -l repo (__dotfiles_repo)
    if test -z "$repo"
        echo "dotrollback: set DOTFILES_REPO or clone dotfiles to ~/dotfiles" 1>&2
        return 1
    end

    "$repo/bin/rollback" $argv
end


# Added by Antigravity CLI installer
set -gx PATH "/home/ks/.local/bin" $PATH
set -gx BROWSER firefox
