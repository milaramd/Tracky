// rust-embed only tracks files it already knows about; watching the directories
// makes a release build pick up newly added ones too.
fn main() {
    println!("cargo::rerun-if-changed=static");
    println!("cargo::rerun-if-changed=data");
}
