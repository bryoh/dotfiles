set nocompatible              " be iMproved, required
set t_Co=256

" Use one package tree without loading duplicates from previous installs.
if isdirectory(expand('~/.local/share/dotfiles/current/vim/pack'))
  let &packpath = expand('~/.local/share/dotfiles/current/vim') . ',' . $VIMRUNTIME
endif
" Native package loading happens after vimrc, so add theme runtime now.
packadd! color-scheme-holokai-for-vim
filetype plugin indent on    " required

set nu "set number
set rnu "I like relative line numbers now"
set ruler
set wildmenu
set wildmode=longest:full,full
if exists("+inccommand")
  set inccommand=split
endif
set cursorline

"Map J and K to move lines around in visual mode
nnoremap <silent> J :<C-U>exec "exec 'norm m`' \| move +" . (0+v:count1)<CR>==``
nnoremap <silent> K :<C-U>exec "exec 'norm m`' \| move -" . (1+v:count1)<CR>==``
xnoremap <silent> J :<C-U>exec "'<,'>move '>+" . (0+v:count1)<CR>gv=gv
xnoremap <silent> K :<C-U>exec "'<,'>move '<-" . (1+v:count1)<CR>gv=gv

"indent blocks without losing selection
xnoremap < <gv
xnoremap > >gv
" Prevent swapfiles from being detected in version control systems
"set noswapfile
for s:dir in ['backup', 'swap', 'undo']
  call mkdir(expand('~/.vim/' . s:dir), 'p', 0700)
endfor
set backupdir=~/.vim/backup//
set directory=~/.vim/swap//
set undodir=~/.vim/undo//

" Copy with leader key * from/to vim + from/to system
if executable('dot-clipboard')
  function! s:Copy(text) abort
    call system('dot-clipboard copy', a:text)
  endfunction
  function! s:Selection(type) abort
    let l:save = getreginfo('z')
    if a:type ==# 'visual'
      silent normal! gv"zy
    elseif a:type ==# 'line'
      silent normal! '[V']"zy
    else
      silent normal! `[v`]"zy
    endif
    call s:Copy(getreg('z'))
    call setreg('z', l:save)
  endfunction
  function! s:Paste() abort
    let l:save = getreginfo('z')
    call setreg('z', system('dot-clipboard paste'))
    silent normal! "zp
    call setreg('z', l:save)
  endfunction
  nnoremap <silent> <Leader>y :set operatorfunc=<SID>Selection<CR>g@
  xnoremap <silent> <Leader>y :<C-u>call <SID>Selection('visual')<CR>
  nnoremap <silent> <Leader>Y :call <SID>Copy(getline('.') . "\n")<CR>
  nnoremap <silent> <Leader>p :call <SID>Paste()<CR>
  nnoremap <silent> <Leader>P :call <SID>Paste()<CR>
elseif has("clipboard")
  set clipboard=unnamedplus
  noremap <Leader>y "+y
  noremap <Leader>p "+p
  noremap <Leader>Y "+y
  noremap <Leader>P "+p
endif
noremap <Leader>b :Buffers<CR>
nnoremap <Leader>f :Rg<CR>

"Split behavior
"set splitbelow
set splitright
set previewheight=20
au BufEnter ?* call PreviewHeightWorkAround()
func! PreviewHeightWorkAround()
    if &previewwindow
        exec 'setlocal winheight='.&previewheight
    endif
endfunc

"Resize splits
nnoremap <silent> <Leader>+ :exe "resize " . (winheight(0) * 3/2)<CR>
nnoremap <silent> <Leader>- :exe "resize " . (winheight(0) * 2/3)<CR>

"split navigations
nnoremap <C-J> <C-W><C-J>
nnoremap <C-K> <C-W><C-K>
nnoremap <C-L> <C-W><C-L>
nnoremap <C-H> <C-W><C-H>

"tmux navigator
let g:tmux_navigator_no_mappings = 1

nnoremap <silent> <c-h> :TmuxNavigateLeft<cr>
nnoremap <silent> <c-j> :TmuxNavigateDown<cr>
nnoremap <silent> <c-k> :TmuxNavigateUp<cr>
nnoremap <silent> <c-l> :TmuxNavigateRight<cr>
"nnoremap <silent> <c-> :TmuxNavigatePrevious<cr>


" Set foldmethod
set foldmethod=syntax
set foldlevelstart=1
let javaScript_fold=1
" Filetype detection selects the appropriate syntax.

"Code folding with simply fold
set nofoldenable "disable automatic folding
"nnoremap <space> zc
let g:SimpylFold_docstring_preview=1
let g:SimpylFold_fold_docstring=0
let b:SimpylFold_fold_docstring=0
let g:SimpylFold_fold_import=0
let b:SimpylFold_fold_import=0

"Solarized colours
syntax enable
set background=dark
let g:solarized_termcolors=256

let g:solarized_termtrans = 1
"let g:airline_theme='solarized'
"let g:airline_solarized_bg='dark'


if !empty(globpath(&rtp, "colors/holokai.vim"))
  colorscheme holokai
else
  colorscheme default
endif
" ---------------------------------- "
"  Python Stuff
" ---------------------------------- "
map <F8> oconte=context if 'context' in locals() else None<CR>__import__('ipdb').set_trace() <CR><Esc>
"
" ---------------------------------- "
" Use Vim's tag support when a compiled language server is unavailable.
set completeopt+=preview
nnoremap <F2> :split<CR><C-]>
nnoremap <F3> :vsplit<CR><C-]>
nnoremap <F4> <C-]>
nnoremap <leader><F5> :close<CR>
if executable('rg')
  let g:ackprg = 'rg --vimgrep --smart-case'
endif
" Configure  Syntax hightlighting, look and feel
" ---------------------------------------------- "
"tab to 4 spaces rules
if has("autocmd")
    " Use filetype detection and file-based automatic indenting.
    filetype plugin indent on

    " Use actual tab chars in Makefiles.
    autocmd FileType make set tabstop=8 shiftwidth=8 softtabstop=0 noexpandtab
endif

" For everything else, use a tab width of 4 space chars.
set tabstop=4       " The width of a TAB is set to 4.
                    " Still it is a \t. It is just that
                    " Vim will interpret it to be having
                    " a width of 4.
set shiftwidth=4    " Indents will have a width of 4.
set softtabstop=4   " Sets the number of columns for a TAB.
set expandtab       " Expand TABs to spaces.


au BufNewFile,BufRead *.py
    \ set tabstop=4 |
    \ set softtabstop=4 |
    \ set shiftwidth=4 |
    \ set expandtab |
    \ set autoindent |
    \ set fileformat=unix

"Black settings
"autocmd BufWritePre *.py execute ':Black'
"let g:black_virtualenv='/.virtualenvs/pit3'
"let g:loaded_python3_provider=0
"let g:black_linelength=180
"let g:black_skip_string_normalization=1

"Test mappings
nmap <silent> t<C-n> :TestNearest<CR>
nmap <silent> t<C-f> :TestFile<CR>
nmap <silent> t<C-s> :TestSuite<CR>
nmap <silent> t<C-l> :TestLast<CR>
nmap <silent> t<C-g> :TestVisit<CR>

"pytest mapping
"nmap <silent><Leader>f <Esc>:Pytest file<CR>
"nmap <silent><Leader>c <Esc>:Pytest class<CR>
"nmap <silent><Leader>m <Esc>:Pytest method<CR>

"Syntastic
"let python_highlight_all=1
"syntax on
"set statusline+=%#warningmsg#
"set statusline+=%{SyntasticStatuslineFlag()}
"set statusline+=%*
"let g:syntastic_javascript_checkers=['eslint']
"let g:syntastic_always_populate_loc_list = 0
"let g:syntastic_auto_loc_list = 0
"let g:syntastic_check_on_open = 0
"let g:syntastic_check_on_wq = 0

"let g:ale_fix_on_save = 1


"bootstrap snippets
let g:snipMate = {}
" let g:snips_trigger_key = '<tab>'

" ---------------------------------------------- "
" Configure File browsing
" ---------------------------------------------- "
"Get NERDTree
"Open NERDTree with Ctrl-n
nnoremap <C-n> :NERDTreeToggle<CR>
"autocmd VimEnter * NERDTree
"autocmd VimEnter * wincmd p " Do not focus cursor on NERDTree
let NERDTreeMinimalUI = 1
let NERDTreeDirArrows = 1
let NERDTreeIgnore=['^node_modules$[[dir]]', '\.pyc$', '\~$'] "ignore files in NERDTree
let NERDTreeShowLineNumbers=1
autocmd FileType nerdtree setlocal relativenumber

" Git stuff
let g:gitgutter_max_signs = 500  " default value for detecting changes

"Powerline-plugin
"python from powerline.vim import setup as powerline_setup

"python powerline_setup()
"python del powerline_setup
set laststatus=2

" Taskwarrior
let g:task_rc_override = 'rc.defaultheight=0'
let g:task_rc_override = 'rc.defaultwidth=0'
au BufNewFile,BufRead Jenkinsfile setf groovy

" vimwiki
"
let wiki_1 = {}
let wiki_1.path = '~/friendly-barnacle/vimwiki/'
let wiki_1.path_html = '~/friendly-barnacle/vimwiki_html/'

"let wiki_2 = {}
"let wiki_2.path = '~/friendly-barnacle/vimwiki/'
"let wiki_2.path_html = '~/friendly-barnacle/vimwiki_html/'

let g:vimwiki_list = [wiki_1,] " wiki_2]
let g:vimwiki_list = [{'path':'~/friendly-barnacle/vimwiki/', 'path_html':'~/friendly-barnacle/vimwiki_html/'}]

"Open vim help on a vertical split
augroup vimrc_help
    autocmd!
    autocmd BufEnter *.txt if &buftype == 'help' | wincmd L | endif
augroup END
