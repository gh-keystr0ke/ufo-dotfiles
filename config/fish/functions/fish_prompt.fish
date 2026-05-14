function fish_prompt
    set_color cyan

    if string match -q -- "$HOME*" "$PWD"
        set path (prompt_pwd)
        set path (string replace -r '^~' 'λ ' -- $path)
    else
        set path "Ω $PWD"
    end

    printf '%s > ' $path
    set_color normal
end
