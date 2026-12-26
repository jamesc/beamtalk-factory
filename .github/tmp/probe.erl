-module(probe).
-export([files/0, cwd/0, load/0]).
quiet() -> logger:set_primary_config(level, error).
look() -> catch beamtalk_exec_port:run(<<"/bin/sh">>, [<<"-c">>, <<"exit 0">>], #{timeout => 20000}).
direct() ->
    F = os:getenv("BEAMTALK_EXEC_PORT_BIN"),
    {file:read_file_info(F), file:get_cwd(), os:find_executable("beamtalk-exec")}.
short({error, _} = E) -> E;
short({ok, _}) -> ok;
short(X) -> X.
%% The table of files is full, then has 1, 2, ... free places.
files() ->
    quiet(),
    look(), direct(), catch file:open("nothing", [read, raw]),
    {Why, Fds} = open([]),
    {Out, Rest} = lists:foldl(fun(N, {O, [H | T]}) ->
        D = direct(), R = look(),
        file:close(H),
        {[{N, D, R} | O], T}
    end, {[], Fds}, lists:seq(0, 12)),
    [file:close(F) || F <- Rest],
    io:format("opened ~p files, stopped by ~p~n", [length(Fds), Why]),
    [io:format("free ~p: stat ~p cwd ~p path ~p run ~0P~n", [N, short(I), short(C), P, R, 25])
     || {N, {I, C, P}, R} <- lists:reverse(Out)].
open(L) ->
    case file:open("probe.erl", [read, raw]) of
        {ok, F} -> open([F | L]);
        {error, R} -> {R, L}
    end.
%% The current directory is gone.
cwd() ->
    quiet(),
    file:make_dir("gone"), ok = file:set_cwd("gone"), file:del_dir("../gone"),
    {I, C, P} = direct(),
    io:format("stat ~p cwd ~p path ~p run ~0P~n", [short(I), C, P, look(), 25]).
%% 40 processes run a program for 20 s; another one changes PATH as the tests do.
load() ->
    quiet(),
    End = erlang:monotonic_time(millisecond) + 20000,
    Path = os:getenv("PATH"),
    Self = self(),
    spawn(fun F() -> os:putenv("PATH", "/x:" ++ Path), os:putenv("PATH", Path), timer:sleep(1), F() end),
    [spawn(fun() -> Self ! {done, loop(End, #{})} end) || _ <- lists:seq(1, 40)],
    All = lists:foldl(fun(_, Acc) ->
        receive {done, M} -> maps:merge_with(fun(_, A, B) -> A + B end, Acc, M) end end, #{}, lists:seq(1, 40)),
    io:format("~p~n", [All]).
loop(End, M) ->
    case erlang:monotonic_time(millisecond) > End of
        true -> M;
        false ->
            K = case look() of {ok, S, _, _} -> {ok, S}; X -> X end,
            loop(End, maps:update_with(K, fun(N) -> N + 1 end, 1, M))
    end.
